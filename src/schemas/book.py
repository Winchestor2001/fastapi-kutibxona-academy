"""Kitob uchun so'rov va javob sxemalari."""

from pydantic import BaseModel, Field, ConfigDict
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
    """Kitob haqidagi javob."""

    id: int
    title: str
    publish_year: int | None
    is_available: bool
    author_id: int

    model_config = ConfigDict(from_attributes=True)
