"""Kitob ijarasi bilan bog'liq biznes mantiq.

Asosiy invariant: kitob ijaraga berilganda `Books.is_available` `False`
bo'ladi, qaytarilganda `True`. Ikkala o'zgarish ham ijara yozuvi bilan
bitta tranzaksiyada bajariladi — aks holda kitob "yo'qolib" qolishi mumkin.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import ConflictError, NotFoundError
from src.core.utils import utc_now
from src.database.models import Loans
from src.repositories.book import BookRepo
from src.repositories.loan import LoanRepo
from src.schemas.loan import CreateLoanSchema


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
            raise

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
            raise ConflictError("Book is already returned")

        book = await self.book_repo.get_by_id(session, book_id=loan.book_id)

        try:
            loan.return_at = utc_now()

            # Kitob nazariy jihatdan o'chirilgan bo'lishi mumkin (FK RESTRICT
            # buni to'sadi, lekin himoya sifatida tekshirib qo'yamiz).
            if book:
                book.is_available = True

            loan = await self.loan_repo.update(session=session, data=loan)

            await session.commit()
            await session.refresh(loan)
        except Exception:
            await session.rollback()
            raise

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
            raise NotFoundError("Loan not found")

        return loan
