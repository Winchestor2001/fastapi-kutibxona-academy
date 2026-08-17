from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from src.database.models import Authors
from src.schemas.author import UpdateAuthorSchema


class AuthorRepo:
    async def create(self, session: AsyncSession, data: Authors) -> Authors:
        session.add(data)
        await session.flush()

        return data

    async def get_by_id(self, session: AsyncSession, author_id: int) -> Authors | None:
        stmt = select(Authors).where(Authors.id == author_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_name(
        self, session: AsyncSession, author_name: str
    ) -> Authors | None:
        stmt = select(Authors).where(Authors.full_name == author_name)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all(self, session: AsyncSession) -> list[Authors]:
        stmt = select(Authors).order_by(Authors.id.desc())
        result = await session.execute(stmt)
        return result.scalars().all()

    async def update(
        self, session: AsyncSession, data: Authors
    ) -> Authors:
        await session.flush()
        return data

    async def delete(
        self,
        session: AsyncSession,
        author: Authors,
    ) -> None:
        await session.delete(author)
        await session.flush()
