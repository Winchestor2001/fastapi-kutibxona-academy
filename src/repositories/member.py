from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import Members


class MemberRepo:
    async def create(self, session: AsyncSession, data: Members) -> Members:
        session.add(data)
        await session.flush()

        return data

    async def get_by_id(self, session: AsyncSession, member_id: int) -> Members | None:
        stmt = select(Members).where(Members.id == member_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_name(
            self, session: AsyncSession, member_name: str
    ) -> Members | None:
        stmt = select(Members).where(Members.full_name == member_name)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_email(
            self, session: AsyncSession, member_email: str
    ) -> Members | None:
        stmt = select(Members).where(Members.email == member_email)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()