from database.models import Books
from schemas.book import CreateBookschema
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select


class BookRepo:

    async def create(self, session: AsyncSession, data: CreateBookschema) -> Books:
        book = Books(
            title=data.title,
            publish_year=data.publish_year,
            is_available=data.is_available,
            author_id=data.author_id
        )
        session.add(book)
        await session.commit()
        return book

    async def get_by_id(self, session: AsyncSession, book_id: int) -> Books | None:
        stmt = select(Books).where(Books.id == book_id)
        result = await session.execute(stmt)
        return result.scalars().one_or_none()

    async def get_all(
            self, 
            session: AsyncSession,
            q: str | None,
            author_id: int | None,
            is_available: bool = True
        ) -> list[Books]:
        stmt = select(Books)

        if q:
            stmt = stmt.where(Books.title.ilike(f"%{q}%"))

        if author_id:
            stmt = stmt.where(Books.author_id == author_id)

        if is_available:
            stmt = stmt.where(Books.is_available)

        stmt = (
            stmt.order_by(Books.id.desc())
        )

        result = await session.execute(stmt)
        return list(result.scalars().all())
