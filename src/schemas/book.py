"""Kitob uchun so'rov va javob sxemalari."""

from pydantic import BaseModel, Field, ConfigDict, computed_field

from src.core.storage import build_media_url
from src.schemas.base_schemas import DateTimeSchema


class CreateBookschema(BaseModel):
    """Yangi kitob qo'shish so'rovi."""

    title: str = Field(min_length=2, max_length=255)
    publish_year: int | None = Field(
        default=None,
        ge=1000,
        le=2100
    )
    is_available: bool = Field(True)
    author_id: int = Field(gt=0)


class UpdateBookschema(BaseModel):
    """Kitobni qisman yangilash (PATCH) so'rovi.

    `is_available` ataylab yo'q — uni faqat `LoanService` o'zgartiradi,
    aks holda ijaradagi kitobni qo'lda "bo'sh" deb belgilash mumkin bo'lardi.
    """

    title: str | None = Field(default=None, min_length=2, max_length=255)
    publish_year: int | None = Field(
        default=None,
        ge=1000,
        le=2100
    )


class BookDetailSchema(DateTimeSchema):
    """Kitob haqidagi javob.

    Fayllar javobga ikki ko'rinishda tushadi:

    * `image_path` / `file_path` — bazadagi ichki yo'l;
    * `image_url` / `file_url` — mijoz to'g'ridan-to'g'ri ochadigan manzil.

    Ikkinchisi bazada saqlanmaydi, har bir javobda hisoblanadi. Shu tufayli
    `MEDIA_URL_PREFIX` sozlamasi o'zgarsa, eski yozuvlarni tuzatish shart
    emas — URL keyingi javobdayoq yangi prefiks bilan chiqadi.
    """

    id: int
    title: str
    publish_year: int | None
    is_available: bool
    author_id: int
    image_path: str | None = None
    file_path: str | None = None

    model_config = ConfigDict(from_attributes=True)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def image_url(self) -> str | None:
        """Muqova rasmining to'liq manzili (rasm yo'q bo'lsa — `None`)."""
        return build_media_url(self.image_path)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def file_url(self) -> str | None:
        """Kitob faylining to'liq manzili (fayl yo'q bo'lsa — `None`)."""
        return build_media_url(self.file_path)
