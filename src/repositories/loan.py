"""Ijaralar jadvali bilan ishlovchi repozitoriy."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import Loans


class LoanRepo:
    """`loans` jadvali uchun so'rovlar.

    Ijara yozuvi hech qachon o'chirilmaydi — kitob qaytarilganda faqat
    `return_at` to'ldiriladi, yozuvning o'zi tarix sifatida qoladi.
    """

    async def create(self, session: AsyncSession, data: Loans) -> Loans:
        """Yangi ijara yozuvini qo'shadi va ID olish uchun `flush` qiladi."""
        session.add(data)
        await session.flush()

        return data

    async def get_by_id(self, session: AsyncSession, loan_id: int) -> Loans | None:
        """ID bo'yicha ijarani qaytaradi, topilmasa `None`."""
        stmt = select(Loans).where(Loans.id == loan_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_by_book_id(
        self, session: AsyncSession, book_id: int
    ) -> Loans | None:
        """Kitobning qaytarilmagan ijarasini qaytaradi.

        Nazariy jihatdan bunday yozuv bittadan ko'p bo'lmasligi kerak, lekin
        `scalar_one_or_none()` o'rniga `first()` ishlatilgan — ma'lumot
        buzilgan holatda ham xato ko'tarilmasin.
        """
        stmt = select(Loans).where(
            Loans.book_id == book_id,
            Loans.return_at.is_(None),
        )
        result = await session.execute(stmt)
        return result.scalars().first()

    async def get_by_member_id(
        self,
        session: AsyncSession,
        member_id: int,
        active_only: bool = False,
    ) -> list[Loans]:
        """A'zoning ijaralarini yangisidan eskisiga qarab qaytaradi.

        Args:
            active_only: `True` bo'lsa, faqat qaytarilmagan kitoblar.
        """
        stmt = select(Loans).where(Loans.member_id == member_id)

        if active_only:
            stmt = stmt.where(Loans.return_at.is_(None))

        stmt = stmt.order_by(Loans.id.desc())

        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def get_all(
        self,
        session: AsyncSession,
        member_id: int | None = None,
        active_only: bool = False,
    ) -> list[Loans]:
        """Barcha a'zolarning ijaralarini qaytaradi — admin paneli uchun.

        `get_by_member_id()` dan farqi: a'zo bo'yicha filtr majburiy emas.
        Shuning uchun bu metod alohida turadi — a'zo endpoint'i tasodifan
        `member_id=None` bilan chaqirilsa, o'zganing ijaralarini ko'rsatib
        qo'yishi mumkin bo'lardi.

        Args:
            member_id: Berilsa — faqat shu a'zonikilar.
            active_only: `True` bo'lsa, faqat qaytarilmagan kitoblar.
        """
        stmt = select(Loans)

        if member_id is not None:
            stmt = stmt.where(Loans.member_id == member_id)

        if active_only:
            stmt = stmt.where(Loans.return_at.is_(None))

        stmt = stmt.order_by(Loans.id.desc())

        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def exists_by_book_id(self, session: AsyncSession, book_id: int) -> bool:
        """Kitobda ijara tarixi bor-yo'qligini tekshiradi.

        Faqat mavjudlik muhim bo'lgani uchun `LIMIT 1` bilan bitta ustun
        tanlanadi — butun yozuvni yuklash shart emas.
        """
        stmt = select(Loans.id).where(Loans.book_id == book_id).limit(1)
        result = await session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def update(self, session: AsyncSession, data: Loans) -> Loans:
        """O'zgartirilgan ijara obyektini bazaga yuboradi."""
        await session.flush()
        return data
