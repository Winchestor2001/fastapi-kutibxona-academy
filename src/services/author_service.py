from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models.author import Authors
from src.repositories.author import AuthorRepo
from src.schemas.author import CreateAuthorSchema, UpdateAuthorSchema


class AuthorService:
    def __init__(self, author_repo: AuthorRepo):
        self.author_repo = author_repo

    async def create(self, session: AsyncSession, data: CreateAuthorSchema):
        existing_author = await self.author_repo.get_by_name(
            session=session, author_name=data.full_name
        )

        if existing_author:
            raise ValueError("Author already exists")

        try:
            author = Authors(
                full_name=data.full_name
            )

            author = await self.author_repo.create(session=session, data=author)
            await session.commit()
            await session.refresh(author)

            return author
        except Exception:
            await session.rollback()
            raise

    async def get_all(self, session: AsyncSession):
        return await self.author_repo.get_all(session=session)

    async def update(self, session: AsyncSession, author_id: int, data: UpdateAuthorSchema):
        update_data = data.model_dump(exclude_unset=True)
        author = await self.author_repo.get_by_id(session, author_id=author_id)

        if not author:
            raise ValueError("Author not found")

        for field, value in update_data.items():
            setattr(author, field, value)

        updated_author = await self.author_repo.update(session=session, data=author)
        await session.commit()
        return updated_author

    async def get_by_id(self, session: AsyncSession, author_id: int) -> Authors:
        author = await self.author_repo.get_by_id(session, author_id=author_id)
        if not author:
            raise ValueError("Author not found")
        return author

    async def delete(self, session: AsyncSession, author_id: int) -> None:
        author = await self.author_repo.get_by_id(session, author_id=author_id)
        if not author:
            raise ValueError("Author not found")
        await self.author_repo.delete(session=session, author=author)
        await session.commit()