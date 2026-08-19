"""Mualliflar jadvali bilan ishlovchi repozitoriy."""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from src.database.models import Authors
from src.schemas.author import UpdateAuthorSchema


class AuthorRepo:
    """`authors` jadvali uchun CRUD amallari."""

    async def create(self, session: AsyncSession, data: Authors) -> Authors:
        """Yangi muallifni sessiyaga qo'shadi va ID olish uchun `flush` qiladi."""
        session.add(data)
        await session.flush()

        return data

    async def get_by_id(self, session: AsyncSession, author_id: int) -> Authors | None:
        """ID bo'yicha muallifni qaytaradi, topilmasa `None`."""
        stmt = select(Authors).where(Authors.id == author_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_name(
        self, session: AsyncSession, author_name: str
    ) -> Authors | None:
        """Ism bo'yicha muallifni qaytaradi — dublikat tekshiruvi uchun."""
        stmt = select(Authors).where(Authors.full_name == author_name)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all(self, session: AsyncSession) -> list[Authors]:
        """Barcha mualliflarni yangisidan eskisiga qarab qaytaradi."""
        stmt = select(Authors).order_by(Authors.id.desc())
        result = await session.execute(stmt)
        return result.scalars().all()

    async def update(
        self, session: AsyncSession, data: Authors
    ) -> Authors:
        """O'zgarishlarni bazaga yuboradi.

        Obyekt sessiyaga biriktirilgan bo'lgani uchun maydonlarni servis
        `setattr` bilan o'zgartiradi, bu yerda esa faqat `flush` qilinadi.
        """
        await session.flush()
        return data

    async def delete(
        self,
        session: AsyncSession,
        author: Authors,
    ) -> None:
        """Muallifni o'chiradi (uning kitoblari kaskad bo'yicha o'chadi)."""
        await session.delete(author)
        await session.flush()
