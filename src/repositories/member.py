"""A'zolar jadvali bilan ishlovchi repozitoriy.

Repozitoriy faqat SQL bilan shug'ullanadi: u tranzaksiyani yakunlamaydi
(`commit` qilmaydi) va biznes qoidalarini bilmaydi — bularning ikkalasi ham
servis qatlamining vazifasi.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import Members


class MemberRepo:
    """`members` jadvali uchun CRUD amallari."""

    async def create(self, session: AsyncSession, data: Members) -> Members:
        """Yangi a'zoni sessiyaga qo'shadi va ID olish uchun `flush` qiladi."""
        session.add(data)
        await session.flush()

        return data

    async def get_by_id(self, session: AsyncSession, member_id: int) -> Members | None:
        """ID bo'yicha a'zoni qaytaradi, topilmasa `None`."""
        stmt = select(Members).where(Members.id == member_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_name(
            self, session: AsyncSession, member_name: str
    ) -> Members | None:
        """Ism bo'yicha a'zoni qaytaradi.

        Diqqat: `full_name` unikal emas, shuning uchun ismdosh a'zolar bo'lsa
        `scalar_one_or_none()` xato ko'taradi. Bu metodni takrorlanishni
        tekshirish uchun ishlatmang — buning uchun `get_by_email` bor.
        """
        stmt = select(Members).where(Members.full_name == member_name)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_email(
            self, session: AsyncSession, member_email: str
    ) -> Members | None:
        """Email bo'yicha a'zoni qaytaradi — login va dublikat tekshiruvi uchun."""
        stmt = select(Members).where(Members.email == member_email)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()
