"""Kitoblar jadvali bilan ishlovchi repozitoriy."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import Books
from src.schemas.book import CreateBookschema


class BookRepo:
    """`books` jadvali uchun CRUD amallari."""

    async def create(
        self,
        session: AsyncSession,
        data: CreateBookschema,
        image_path: str | None = None,
        file_path: str | None = None,
    ) -> Books:
        """Sxemadan ORM obyektini yasaydi va ID olish uchun `flush` qiladi.

        Fayl yo'llari sxemada emas, alohida parametrda keladi: ularni mijoz
        yozmaydi, ular fayl diskka saqlangandan keyin `storage` moduli
        qaytargan qiymatlar.
        """
        book = Books(
            title=data.title,
            publish_year=data.publish_year,
            is_available=data.is_available,
            author_id=data.author_id,
            image_path=image_path,
            file_path=file_path,
        )
        session.add(book)
        await session.flush()

        return book

    async def get_by_id(self, session: AsyncSession, book_id: int) -> Books | None:
        """ID bo'yicha kitobni qaytaradi, topilmasa `None`."""
        stmt = select(Books).where(Books.id == book_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all(
        self,
        session: AsyncSession,
        q: str | None = None,
        author_id: int | None = None,
        is_available: bool | None = None,
    ) -> list[Books]:
        """Kitoblarni filtrlab qaytaradi.

        Args:
            q: Sarlavha bo'yicha registrga bog'liq bo'lmagan qismiy qidiruv.
            author_id: Muallif bo'yicha filtr.
            is_available: `None` — filtr qo'llanmaydi, `True`/`False` —
                aynan shu holatdagi kitoblar. Shuning uchun `is not None`
                bilan tekshiriladi: `if is_available:` yozilsa, `False`
                qiymati filtrni butunlay o'tkazib yuborardi.
        """
        stmt = select(Books)

        if q:
            stmt = stmt.where(Books.title.ilike(f"%{q}%"))

        if author_id:
            stmt = stmt.where(Books.author_id == author_id)

        if is_available is not None:
            stmt = stmt.where(Books.is_available.is_(is_available))

        stmt = stmt.order_by(Books.id.desc())

        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def update(self, session: AsyncSession, data: Books) -> Books:
        """O'zgartirilgan kitob obyektini bazaga yuboradi."""
        await session.flush()
        return data

    async def delete(self, session: AsyncSession, book: Books) -> None:
        """Kitobni o'chiradi.

        Ijara tarixi bo'lsa baza `RESTRICT` bilan to'xtatadi — shuning uchun
        servis oldindan `LoanRepo.exists_by_book_id` bilan tekshiradi.
        """
        await session.delete(book)
        await session.flush()
