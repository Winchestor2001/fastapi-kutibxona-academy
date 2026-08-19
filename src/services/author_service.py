"""Mualliflar bilan bog'liq biznes mantiq.

Servis qatlami tranzaksiyani boshqaradi (`commit` / `rollback`) va qoidalar
buzilganda `src.core.exceptions` dagi xatolarni ko'taradi; HTTP haqida esa
hech narsa bilmaydi.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import ConflictError, NotFoundError
from src.database.models.author import Authors
from src.repositories.author import AuthorRepo
from src.schemas.author import CreateAuthorSchema, UpdateAuthorSchema


class AuthorService:
    """Muallif ustidagi amallar."""

    def __init__(self, author_repo: AuthorRepo):
        self.author_repo = author_repo

    async def create(self, session: AsyncSession, data: CreateAuthorSchema):
        """Yangi muallif yaratadi.

        Raises:
            ConflictError: Shu ismli muallif allaqachon mavjud.
        """
        existing_author = await self.author_repo.get_by_name(
            session=session, author_name=data.full_name
        )

        if existing_author:
            raise ConflictError("Author already exists")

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
        """Barcha mualliflar ro'yxatini qaytaradi."""
        return await self.author_repo.get_all(session=session)

    async def update(self, session: AsyncSession, author_id: int, data: UpdateAuthorSchema):
        """Muallifni qisman yangilaydi.

        `exclude_unset=True` — so'rovda yuborilmagan maydonlar tegilmaydi,
        shuning uchun `null` yuborish va maydonni tashlab ketish farqlanadi.

        Raises:
            NotFoundError: Muallif topilmadi.
        """
        update_data = data.model_dump(exclude_unset=True)
        author = await self.author_repo.get_by_id(session, author_id=author_id)

        if not author:
            raise NotFoundError("Author not found")

        for field, value in update_data.items():
            setattr(author, field, value)

        updated_author = await self.author_repo.update(session=session, data=author)
        await session.commit()
        return updated_author

    async def get_by_id(self, session: AsyncSession, author_id: int) -> Authors:
        """ID bo'yicha muallifni qaytaradi.

        Raises:
            NotFoundError: Muallif topilmadi.
        """
        author = await self.author_repo.get_by_id(session, author_id=author_id)
        if not author:
            raise NotFoundError("Author not found")
        return author

    async def delete(self, session: AsyncSession, author_id: int) -> None:
        """Muallifni va uning kitoblarini o'chiradi.

        Raises:
            NotFoundError: Muallif topilmadi.
        """
        author = await self.author_repo.get_by_id(session, author_id=author_id)
        if not author:
            raise NotFoundError("Author not found")
        await self.author_repo.delete(session=session, author=author)
        await session.commit()
