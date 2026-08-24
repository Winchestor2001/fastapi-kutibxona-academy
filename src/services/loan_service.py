"""Kitob ijarasi bilan bog'liq biznes mantiq.

Asosiy invariant: kitob ijaraga berilganda `Books.is_available` `False`
bo'ladi, qaytarilganda `True`. Ikkala o'zgarish ham ijara yozuvi bilan
bitta tranzaksiyada bajariladi — aks holda kitob "yo'qolib" qolishi mumkin.

Shu invariant tufayli ijara amallari kitoblar keshini ham bo'shatadi:
`GET /books?is_available=true` javobi ijara berilishi bilanoq eskiradi.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from loggers import get_logger
from src.core.cache import BOOKS_PREFIX, invalidate
from src.core.exceptions import ConflictError, NotFoundError
from src.core.utils import utc_now
from src.database.models import Loans
from src.repositories.book import BookRepo
from src.repositories.loan import LoanRepo
from src.schemas.loan import CreateLoanSchema

logger = get_logger(__name__)


class LoanService:
    """Ijara ustidagi amallar."""

    def __init__(self, loan_repo: LoanRepo, book_repo: BookRepo) -> None:
        self.loan_repo = loan_repo
        self.book_repo = book_repo

    async def create(
        self, session: AsyncSession, member_id: int, data: CreateLoanSchema
    ) -> Loans:
        """Kitobni a'zoga ijaraga beradi.

        `member_id` so'rov tanasidan emas, tokendan keladi — shuning uchun
        boshqa a'zo nomidan kitob olib bo'lmaydi.

        Raises:
            NotFoundError: Kitob topilmadi.
            ConflictError: Kitob allaqachon kimningdir qo'lida.
        """
        book = await self.book_repo.get_by_id(session, book_id=data.book_id)

        if not book:
            raise NotFoundError("Book not found")

        if not book.is_available:
            logger.warning(
                "Ijara rad etildi — kitob band: book_id=%s member_id=%s",
                data.book_id,
                member_id,
            )
            raise ConflictError("Book is already on loan")

        try:
            loan = await self.loan_repo.create(
                session=session,
                data=Loans(book_id=book.id, member_id=member_id),
            )
            book.is_available = False

            # Ijara yozuvi va kitob holati birgalikda saqlanadi.
            await session.commit()
            await session.refresh(loan)
        except Exception:
            await session.rollback()
            # Bu tranzaksiya kitob holatini ham o'zgartiradi, shuning uchun
            # uzilib qolgan urinish alohida qayd etiladi: `is_available`
            # noto'g'ri qolib ketganiga shubha tug'ilsa, izlash shu yerdan
            # boshlanadi.
            logger.error(
                "Ijara yaratishda xato: book_id=%s member_id=%s",
                data.book_id,
                member_id,
                exc_info=True,
            )
            raise

        logger.info(
            "Kitob ijaraga berildi: loan_id=%s book_id=%s member_id=%s",
            loan.id,
            loan.book_id,
            member_id,
        )

        # Kitobning `is_available` qiymati o'zgardi — kitoblar keshi eskirdi.
        await invalidate(BOOKS_PREFIX)

        return loan

    async def return_book(
        self, session: AsyncSession, member_id: int, loan_id: int
    ) -> Loans:
        """Ijaradagi kitobni qaytaradi.

        Yozuv o'chirilmaydi — faqat `return_at` to'ldiriladi va kitob yana
        bo'sh deb belgilanadi.

        Raises:
            NotFoundError: Ijara topilmadi yoki u boshqa a'zoniki.
            ConflictError: Kitob allaqachon qaytarilgan.
        """
        loan = await self.get_by_id(
            session=session, member_id=member_id, loan_id=loan_id
        )

        if loan.return_at is not None:
            logger.warning(
                "Qaytarish rad etildi — kitob allaqachon qaytarilgan: loan_id=%s",
                loan_id,
            )
            raise ConflictError("Book is already returned")

        book = await self.book_repo.get_by_id(session, book_id=loan.book_id)

        try:
            loan.return_at = utc_now()

            # Kitob nazariy jihatdan o'chirilgan bo'lishi mumkin (FK RESTRICT
            # buni to'sadi, lekin himoya sifatida tekshirib qo'yamiz).
            if book:
                book.is_available = True
            else:
                # Kutilmagan holat: ijara yozuvi bor, kitob esa yo'q.
                logger.error(
                    "Ijaradagi kitob topilmadi: loan_id=%s book_id=%s",
                    loan_id,
                    loan.book_id,
                )

            loan = await self.loan_repo.update(session=session, data=loan)

            await session.commit()
            await session.refresh(loan)
        except Exception:
            await session.rollback()
            logger.error(
                "Kitobni qaytarishda xato: loan_id=%s member_id=%s",
                loan_id,
                member_id,
                exc_info=True,
            )
            raise

        logger.info(
            "Kitob qaytarildi: loan_id=%s book_id=%s member_id=%s",
            loan.id,
            loan.book_id,
            member_id,
        )

        await invalidate(BOOKS_PREFIX)

        return loan

    async def get_by_member_id(
        self, session: AsyncSession, member_id: int, active_only: bool = False
    ) -> list[Loans]:
        """A'zoning ijaralarini qaytaradi.

        Args:
            active_only: `True` bo'lsa, faqat qaytarilmagan kitoblar.
        """
        return await self.loan_repo.get_by_member_id(
            session=session,
            member_id=member_id,
            active_only=active_only,
        )

    async def get_all(
        self,
        session: AsyncSession,
        member_id: int | None = None,
        active_only: bool = False,
    ) -> list[Loans]:
        """Barcha ijaralar — admin paneli uchun.

        Bu yerda hech qanday egalik tekshiruvi yo'q: chaqiruvchi allaqachon
        `loan:read:all` ruxsatidan o'tgan. Boshqa metodlarda esa `member_id`
        tokendan keladi va begona yozuvni ko'rishning iloji yo'q.

        Args:
            member_id: Berilsa — faqat shu a'zonikilar.
            active_only: `True` bo'lsa, faqat qaytarilmagan kitoblar.
        """
        return await self.loan_repo.get_all(
            session=session,
            member_id=member_id,
            active_only=active_only,
        )

    async def get_by_id(
        self, session: AsyncSession, member_id: int, loan_id: int
    ) -> Loans:
        """A'zoning aynan shu ijarasini qaytaradi.

        Raises:
            NotFoundError: Ijara yo'q yoki boshqa a'zoga tegishli.
        """
        loan = await self.loan_repo.get_by_id(session, loan_id=loan_id)

        # Begona ijara "topilmadi" sifatida ko'rinadi — 403 qaytarilsa,
        # bunday ID mavjudligi oshkor bo'lardi.
        if not loan or loan.member_id != member_id:
            # Javobda ikkala holat 404 bo'lib ko'rinadi, logda esa
            # farqlanadi: begona ijaraga murojaat oddiy "topilmadi" dan
            # ko'ra ko'proq e'tibor talab qiladi.
            if loan is not None:
                logger.warning(
                    "Begona ijaraga murojaat: loan_id=%s egasi=%s so'ragan=%s",
                    loan_id,
                    loan.member_id,
                    member_id,
                )

            raise NotFoundError("Loan not found")

        return loan
