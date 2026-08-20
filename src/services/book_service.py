"""Kitoblar bilan bog'liq biznes mantiq.

Kesh shu qatlamda bo'shatiladi: kitob holati faqat shu yerda o'zgaradi,
demak "kesh eskirdi" degan xabar ham shu yerda tug'iladi. Router qatlamiga
qoldirilsa, yangi endpoint qo'shgan har bir dasturchi keshni tozalashni
eslab qolishi kerak bo'lardi.
"""

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from loggers import get_logger
from src.config import settings
from src.core.cache import BOOKS_PREFIX, invalidate
from src.core.exceptions import ConflictError, NotFoundError
from src.core.storage import (
    BOOK_FILE_DIR,
    BOOK_IMAGE_DIR,
    FILE_EXTENSIONS,
    IMAGE_EXTENSIONS,
    delete_stored_file,
    save_upload,
)
from src.database.models import Books
from src.repositories.author import AuthorRepo
from src.repositories.book import BookRepo
from src.repositories.loan import LoanRepo
from src.schemas.book import CreateBookschema, UpdateBookschema

logger = get_logger(__name__)


class BookService:
    """Kitob ustidagi amallar.

    `author_repo` — muallif mavjudligini tekshirish uchun, `loan_repo` esa
    o'chirishdan oldin ijara tarixini tekshirish uchun kerak.
    """

    def __init__(
        self,
        book_repo: BookRepo,
        author_repo: AuthorRepo,
        loan_repo: LoanRepo,
    ) -> None:
        self.book_repo = book_repo
        self.author_repo = author_repo
        self.loan_repo = loan_repo

    async def create(
        self,
        session: AsyncSession,
        data: CreateBookschema,
        image: UploadFile | None = None,
        file: UploadFile | None = None,
    ) -> Books:
        """Yangi kitob qo'shadi, xohlasa muqova va fayli bilan birga.

        Muallif oldindan tekshiriladi — aks holda FK buzilishi tushunarsiz
        409 bo'lib qaytardi, endi esa aniq 404 "Author not found" bo'ladi.

        Fayllar bazaga yozishdan **oldin** saqlanadi. Sabab: fayl noto'g'ri
        formatda bo'lsa yoki hajmi oshib ketsa, kitob umuman yaratilmasligi
        kerak. Teskarisi bo'lsa, foydalanuvchi 400 xato olardi-yu, kitob esa
        bazada rasmsiz paydo bo'lib qolardi.

        Baza yozuvi xato bersa, allaqachon saqlangan fayllar diskdan
        o'chiriladi — yarim bajarilgan amaldan iz qolmaydi.

        Args:
            session: Faol baza sessiyasi.
            data: Kitob maydonlari.
            image: Muqova rasmi (ixtiyoriy).
            file: Kitobning elektron nusxasi (ixtiyoriy).

        Raises:
            NotFoundError: `author_id` bo'yicha muallif topilmadi.
            UploadError: Fayl formati yoki hajmi mos emas.
        """
        author = await self.author_repo.get_by_id(session, author_id=data.author_id)

        if not author:
            raise NotFoundError("Author not found")

        image_path = await self._save_optional(
            image,
            subdir=BOOK_IMAGE_DIR,
            allowed_extensions=IMAGE_EXTENSIONS,
            max_size_mb=settings.MAX_IMAGE_SIZE_MB,
        )

        try:
            file_path = await self._save_optional(
                file,
                subdir=BOOK_FILE_DIR,
                allowed_extensions=FILE_EXTENSIONS,
                max_size_mb=settings.MAX_FILE_SIZE_MB,
            )
        except Exception:
            # Rasm saqlanib bo'lgan, fayl esa rad etildi — rasmni ham
            # o'chiramiz, aks holda u hech qachon ishlatilmaydi.
            delete_stored_file(image_path)
            raise

        try:
            book = await self.book_repo.create(
                session=session,
                data=data,
                image_path=image_path,
                file_path=file_path,
            )
            await session.commit()
            await session.refresh(book)
        except Exception:
            await session.rollback()
            delete_stored_file(image_path)
            delete_stored_file(file_path)
            logger.error("Kitob yaratishda xato: %s", data.title, exc_info=True)
            raise

        logger.info(
            "Yangi kitob qo'shildi: id=%s title=%s author_id=%s",
            book.id,
            book.title,
            book.author_id,
        )

        # Yangi kitob barcha ro'yxatlarda ko'rinishi kerak, shuning uchun
        # butun `books:` bo'limi tozalanadi.
        await invalidate(BOOKS_PREFIX)

        return book

    async def get_all(
        self,
        session: AsyncSession,
        q: str | None = None,
        author_id: int | None = None,
        is_available: bool | None = None,
    ) -> list[Books]:
        """Kitoblarni filtrlab qaytaradi (barcha filtrlar ixtiyoriy)."""
        return await self.book_repo.get_all(
            session=session,
            q=q,
            author_id=author_id,
            is_available=is_available,
        )

    async def get_by_id(self, session: AsyncSession, book_id: int) -> Books:
        """ID bo'yicha kitobni qaytaradi.

        Raises:
            NotFoundError: Kitob topilmadi.
        """
        book = await self.book_repo.get_by_id(session, book_id=book_id)

        if not book:
            raise NotFoundError("Book not found")

        return book

    async def update(
        self, session: AsyncSession, book_id: int, data: UpdateBookschema
    ) -> Books:
        """Kitobni qisman yangilaydi.

        Raises:
            NotFoundError: Kitob topilmadi.
        """
        book = await self.get_by_id(session=session, book_id=book_id)
        update_data = data.model_dump(exclude_unset=True)

        for field, value in update_data.items():
            setattr(book, field, value)

        try:
            updated_book = await self.book_repo.update(session=session, data=book)
            await session.commit()
            await session.refresh(updated_book)
        except Exception:
            await session.rollback()
            logger.error("Kitobni yangilashda xato: id=%s", book_id, exc_info=True)
            raise

        logger.info(
            "Kitob yangilandi: id=%s maydonlar=%s", book_id, sorted(update_data)
        )

        await invalidate(BOOKS_PREFIX)

        return updated_book

    async def delete(self, session: AsyncSession, book_id: int) -> None:
        """Kitobni o'chiradi.

        Raises:
            NotFoundError: Kitob topilmadi.
            ConflictError: Kitobda ijara tarixi bor.
        """
        book = await self.get_by_id(session=session, book_id=book_id)

        # loans.book_id FK'si ON DELETE RESTRICT — ijara tarixi bo'lsa
        # o'chirish bazada IntegrityError beradi, shuning uchun oldindan
        # tekshirib, tushunarli xabar bilan 409 qaytaramiz.
        if await self.loan_repo.exists_by_book_id(session, book_id=book.id):
            logger.warning(
                "Kitobni o'chirish rad etildi — ijara tarixi bor: id=%s", book.id
            )
            raise ConflictError("Book has loan history and cannot be deleted")

        title = book.title
        image_path = book.image_path
        file_path = book.file_path

        try:
            await self.book_repo.delete(session=session, book=book)
            await session.commit()
        except Exception:
            await session.rollback()
            logger.error("Kitobni o'chirishda xato: id=%s", book_id, exc_info=True)
            raise

        # Fayllar bazadagi yozuv o'chgandan **keyin** o'chiriladi. Teskarisi
        # xavfli: fayl o'chib, `commit` esa xato bersa, bazada mavjud bo'lmagan
        # faylga ishora qolib ketardi.
        delete_stored_file(image_path)
        delete_stored_file(file_path)

        logger.info("Kitob o'chirildi: id=%s title=%s", book_id, title)

        await invalidate(BOOKS_PREFIX)

    async def _save_optional(
        self,
        upload: UploadFile | None,
        *,
        subdir: str,
        allowed_extensions: frozenset[str],
        max_size_mb: int,
    ) -> str | None:
        """Fayl berilgan bo'lsa saqlaydi, berilmagan bo'lsa `None` qaytaradi.

        Kitob yaratishda rasm ham, fayl ham ixtiyoriy. Shu tufayli har bir
        chaqiruv oldida `if upload is None` yozmaslik uchun tekshiruv shu
        yerga yig'ilgan.
        """
        if upload is None:
            return None

        return await save_upload(
            upload,
            subdir=subdir,
            allowed_extensions=allowed_extensions,
            max_size_mb=max_size_mb,
        )

    async def _attach_media(
        self,
        session: AsyncSession,
        book_id: int,
        upload: UploadFile,
        *,
        field: str,
        subdir: str,
        allowed_extensions: frozenset[str],
        max_size_mb: int,
    ) -> Books:
        """Faylni saqlab, uning yo'lini kitobning berilgan ustuniga yozadi.

        Rasm va fayl bir xil tartibda biriktiriladi, farqi faqat ustun nomi
        va ruxsat etilgan formatlarda — shuning uchun mantiq bitta joyda
        yozilgan, `set_image()` va `set_file()` esa uni chaqiradi.

        Amallar tartibi muhim:

        1. fayl diskka yoziladi;
        2. bazadagi yo'l yangilanadi;
        3. **shundan keyin** eski fayl o'chiriladi.

        Agar 2-qadam xato bersa, yangi fayl darrov o'chiriladi — aks holda
        diskda hech kimga ishora qilmaydigan "yetim" fayl qolardi. Eski
        faylga esa 3-qadamgacha tegilmaydi: `commit` muvaffaqiyatsiz
        bo'lsa, kitob eski rasmi bilan ishlashda davom etadi.

        Args:
            session: Faol baza sessiyasi.
            book_id: Kitob ID'si.
            upload: Yuklangan fayl.
            field: `image_path` yoki `file_path`.
            subdir: `media/` ichidagi papka.
            allowed_extensions: Ruxsat etilgan kengaytmalar.
            max_size_mb: Hajm chegarasi.

        Returns:
            Yangilangan kitob.

        Raises:
            NotFoundError: Kitob topilmadi.
            UploadError: Fayl formati yoki hajmi mos emas.
        """
        # Kitob avval tekshiriladi: mavjud bo'lmagan kitob uchun faylni
        # diskka yozib, keyin o'chirib o'tirish keraksiz ish.
        book = await self.get_by_id(session=session, book_id=book_id)
        previous_path = getattr(book, field)

        new_path = await save_upload(
            upload,
            subdir=subdir,
            allowed_extensions=allowed_extensions,
            max_size_mb=max_size_mb,
        )

        try:
            setattr(book, field, new_path)
            book = await self.book_repo.update(session=session, data=book)
            await session.commit()
            await session.refresh(book)
        except Exception:
            await session.rollback()
            delete_stored_file(new_path)
            logger.error(
                "Faylni kitobga biriktirishda xato: id=%s ustun=%s",
                book_id,
                field,
                exc_info=True,
            )
            raise

        # Eski fayl endi hech qayerda ishlatilmaydi.
        delete_stored_file(previous_path)

        logger.info(
            "Kitobga fayl biriktirildi: id=%s ustun=%s yo'l=%s",
            book_id,
            field,
            new_path,
        )

        await invalidate(BOOKS_PREFIX)

        return book

    async def _detach_media(
        self, session: AsyncSession, book_id: int, *, field: str
    ) -> Books:
        """Kitobdan faylni uzadi: bazadagi yo'lni tozalab, faylni o'chiradi.

        Fayl biriktirilmagan bo'lsa ham xato qaytarilmaydi — natija baribir
        so'ralganidek bo'ladi: kitobda fayl yo'q. Bunday amallar
        *idempotent* deyiladi va ularni takrorlash xavfsiz.

        Raises:
            NotFoundError: Kitob topilmadi.
        """
        book = await self.get_by_id(session=session, book_id=book_id)
        current_path = getattr(book, field)

        if current_path is None:
            return book

        try:
            setattr(book, field, None)
            book = await self.book_repo.update(session=session, data=book)
            await session.commit()
            await session.refresh(book)
        except Exception:
            await session.rollback()
            logger.error(
                "Faylni uzishda xato: id=%s ustun=%s", book_id, field, exc_info=True
            )
            raise

        delete_stored_file(current_path)

        logger.info(
            "Kitobdan fayl uzildi: id=%s ustun=%s yo'l=%s",
            book_id,
            field,
            current_path,
        )

        await invalidate(BOOKS_PREFIX)

        return book

    async def set_image(
        self, session: AsyncSession, book_id: int, upload: UploadFile
    ) -> Books:
        """Kitobga muqova rasmini biriktiradi (eskisi bo'lsa, almashtiradi)."""
        return await self._attach_media(
            session=session,
            book_id=book_id,
            upload=upload,
            field="image_path",
            subdir=BOOK_IMAGE_DIR,
            allowed_extensions=IMAGE_EXTENSIONS,
            max_size_mb=settings.MAX_IMAGE_SIZE_MB,
        )

    async def remove_image(self, session: AsyncSession, book_id: int) -> Books:
        """Kitobning muqova rasmini o'chiradi."""
        return await self._detach_media(
            session=session, book_id=book_id, field="image_path"
        )

    async def set_file(
        self, session: AsyncSession, book_id: int, upload: UploadFile
    ) -> Books:
        """Kitobga elektron nusxasini (pdf, epub, ...) biriktiradi."""
        return await self._attach_media(
            session=session,
            book_id=book_id,
            upload=upload,
            field="file_path",
            subdir=BOOK_FILE_DIR,
            allowed_extensions=FILE_EXTENSIONS,
            max_size_mb=settings.MAX_FILE_SIZE_MB,
        )

    async def remove_file(self, session: AsyncSession, book_id: int) -> Books:
        """Kitobning elektron nusxasini o'chiradi."""
        return await self._detach_media(
            session=session, book_id=book_id, field="file_path"
        )
