"""Mualliflar bilan bog'liq biznes mantiq.

Servis qatlami tranzaksiyani boshqaradi (`commit` / `rollback`) va qoidalar
buzilganda `src.core.exceptions` dagi xatolarni ko'taradi; HTTP haqida esa
hech narsa bilmaydi.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from loggers import get_logger
from src.core.cache import AUTHORS_PREFIX, BOOKS_PREFIX, invalidate
from src.core.exceptions import ConflictError, NotFoundError
from src.core.storage import delete_stored_file
from src.database.models.author import Authors
from src.repositories.author import AuthorRepo
from src.repositories.book import BookRepo
from src.schemas.author import CreateAuthorSchema, UpdateAuthorSchema

logger = get_logger(__name__)


class AuthorService:
    """Muallif ustidagi amallar."""

    def __init__(self, author_repo: AuthorRepo, book_repo: BookRepo):
        self.author_repo = author_repo
        # Muallif o'chganda uning kitoblari ham kaskad bilan o'chadi va
        # ularning fayllarini diskdan tozalash kerak bo'ladi — shu tufayli
        # bu servisga kitob repozitoriysi ham kerak.
        self.book_repo = book_repo

    async def create(self, session: AsyncSession, data: CreateAuthorSchema):
        """Yangi muallif yaratadi.

        Raises:
            ConflictError: Shu ismli muallif allaqachon mavjud.
        """
        existing_author = await self.author_repo.get_by_name(
            session=session, author_name=data.full_name
        )

        if existing_author:
            logger.warning(
                "Muallif yaratish rad etildi — ism band: %s", data.full_name
            )
            raise ConflictError("Author already exists")

        try:
            author = Authors(
                full_name=data.full_name
            )

            author = await self.author_repo.create(session=session, data=author)
            await session.commit()
            await session.refresh(author)

            logger.info(
                "Yangi muallif qo'shildi: id=%s full_name=%s",
                author.id,
                author.full_name,
            )

            await invalidate(AUTHORS_PREFIX)

            return author
        except Exception:
            await session.rollback()
            logger.error(
                "Muallif yaratishda xato: %s", data.full_name, exc_info=True
            )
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

        logger.info(
            "Muallif yangilandi: id=%s maydonlar=%s", author_id, sorted(update_data)
        )

        await invalidate(AUTHORS_PREFIX)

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

        Kaskad o'chirish tufayli bitta so'rov bir nechta kitobni ham
        yo'q qiladi — shuning uchun bu amal albatta logga yoziladi.

        Raises:
            NotFoundError: Muallif topilmadi.
        """
        author = await self.author_repo.get_by_id(session, author_id=author_id)
        if not author:
            raise NotFoundError("Author not found")

        full_name = author.full_name

        # Fayl yo'llari o'chirishdan **oldin** yig'iladi: kaskad ishlagach,
        # bu kitoblar bazada qolmaydi va yo'llarni bilib bo'lmaydi.
        books = await self.book_repo.get_all(session=session, author_id=author_id)
        media_paths = [
            path for book in books for path in (book.image_path, book.file_path)
        ]

        await self.author_repo.delete(session=session, author=author)
        await session.commit()

        # Baza yozuvlari o'chgandan keyingina fayllarga tegiladi.
        for media_path in media_paths:
            delete_stored_file(media_path)

        logger.info(
            "Muallif o'chirildi: id=%s full_name=%s (kitoblari bilan birga)",
            author_id,
            full_name,
        )

        # Muallif bilan birga uning kitoblari ham o'chdi (kaskad), shuning
        # uchun kitoblar keshi ham eskirdi. Buni unutish oson va oqibati
        # noxush bo'ladi: ro'yxatda mavjud bo'lmagan kitoblar ko'rinib
        # turadi, ularni ochganda esa 404 chiqadi.
        await invalidate(AUTHORS_PREFIX)
        await invalidate(BOOKS_PREFIX)
