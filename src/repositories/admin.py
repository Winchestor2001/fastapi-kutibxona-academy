"""Adminlar jadvali bilan ishlovchi repozitoriy.

Boshqa repozitoriylardagi kabi: bu qatlam faqat SQL yozadi, `commit`
qilmaydi va biznes qoidalarini bilmaydi.
"""

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import Admins


class AdminRepo:
    """`admins` jadvali uchun CRUD amallari."""

    async def create(self, session: AsyncSession, data: Admins) -> Admins:
        """Yangi adminni sessiyaga qo'shadi va ID olish uchun `flush` qiladi."""
        session.add(data)
        await session.flush()

        return data

    async def get_by_id(self, session: AsyncSession, admin_id: int) -> Admins | None:
        """ID bo'yicha adminni qaytaradi, topilmasa `None`."""
        stmt = select(Admins).where(Admins.id == admin_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_username(
        self, session: AsyncSession, username: str
    ) -> Admins | None:
        """Login bo'yicha adminni qaytaradi.

        `username` bazada unikal, shuning uchun bu metod Basic Auth uchun
        ham, dublikat tekshiruvi uchun ham xavfsiz.
        """
        stmt = select(Admins).where(Admins.username == username)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all(self, session: AsyncSession) -> list[Admins]:
        """Barcha adminlarni ID bo'yicha tartiblab qaytaradi."""
        stmt = select(Admins).order_by(Admins.id)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def count(self, session: AsyncSession) -> int:
        """Adminlar sonini qaytaradi — birinchi admin bor-yo'qligini bilish uchun."""
        stmt = select(func.count(Admins.id))
        result = await session.execute(stmt)
        return result.scalar()

    async def update(self, session: AsyncSession, data: Admins) -> Admins:
        """O'zgartirilgan admin obyektini bazaga yuboradi."""
        await session.flush()
        return data

    async def delete(self, session: AsyncSession, admin: Admins) -> None:
        """Adminni o'chiradi."""
        await session.delete(admin)
        await session.flush()
