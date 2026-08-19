"""Kitoblar bilan bog'liq biznes mantiq."""

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import ConflictError, NotFoundError
from src.database.models import Books
from src.repositories.author import AuthorRepo
from src.repositories.book import BookRepo
from src.repositories.loan import LoanRepo
from src.schemas.book import CreateBookschema, UpdateBookschema


class BookService:
    """Kitob ustidagi amallar.

    `author_repo` — muallif mavjudligini tekshirish uchun, `loan_repo` esa
    o'chirishdan oldin ijara tarixini tekshirish uchun kerak.
    """

    def __init__(
        self,
        book_repo: BookRepo,
        author_repo: AuthorRepo,
        loan_repo: LoanRepo,
    ) -> None:
        self.book_repo = book_repo
        self.author_repo = author_repo
        self.loan_repo = loan_repo

    async def create(self, session: AsyncSession, data: CreateBookschema) -> Books:
        """Yangi kitob qo'shadi.

        Muallif oldindan tekshiriladi — aks holda FK buzilishi tushunarsiz
        409 bo'lib qaytardi, endi esa aniq 404 "Author not found" bo'ladi.

        Raises:
            NotFoundError: `author_id` bo'yicha muallif topilmadi.
        """
        author = await self.author_repo.get_by_id(session, author_id=data.author_id)

        if not author:
            raise NotFoundError("Author not found")

        try:
            book = await self.book_repo.create(session=session, data=data)
            await session.commit()
            await session.refresh(book)
        except Exception:
            await session.rollback()
            raise

        return book

    async def get_all(
        self,
        session: AsyncSession,
        q: str | None = None,
        author_id: int | None = None,
        is_available: bool | None = None,
    ) -> list[Books]:
        """Kitoblarni filtrlab qaytaradi (barcha filtrlar ixtiyoriy)."""
        return await self.book_repo.get_all(
            session=session,
            q=q,
            author_id=author_id,
            is_available=is_available,
        )

    async def get_by_id(self, session: AsyncSession, book_id: int) -> Books:
        """ID bo'yicha kitobni qaytaradi.

        Raises:
            NotFoundError: Kitob topilmadi.
        """
        book = await self.book_repo.get_by_id(session, book_id=book_id)

        if not book:
            raise NotFoundError("Book not found")

        return book

    async def update(
        self, session: AsyncSession, book_id: int, data: UpdateBookschema
    ) -> Books:
        """Kitobni qisman yangilaydi.

        Raises:
            NotFoundError: Kitob topilmadi.
        """
        book = await self.get_by_id(session=session, book_id=book_id)
        update_data = data.model_dump(exclude_unset=True)

        for field, value in update_data.items():
            setattr(book, field, value)

        try:
            updated_book = await self.book_repo.update(session=session, data=book)
            await session.commit()
            await session.refresh(updated_book)
        except Exception:
            await session.rollback()
            raise

        return updated_book

    async def delete(self, session: AsyncSession, book_id: int) -> None:
        """Kitobni o'chiradi.

        Raises:
            NotFoundError: Kitob topilmadi.
            ConflictError: Kitobda ijara tarixi bor.
        """
        book = await self.get_by_id(session=session, book_id=book_id)

        # loans.book_id FK'si ON DELETE RESTRICT — ijara tarixi bo'lsa
        # o'chirish bazada IntegrityError beradi, shuning uchun oldindan
        # tekshirib, tushunarli xabar bilan 409 qaytaramiz.
        if await self.loan_repo.exists_by_book_id(session, book_id=book.id):
            raise ConflictError("Book has loan history and cannot be deleted")

        try:
            await self.book_repo.delete(session=session, book=book)
            await session.commit()
        except Exception:
            await session.rollback()
            raise
