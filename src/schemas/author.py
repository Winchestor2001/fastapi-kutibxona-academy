"""Muallif uchun so'rov va javob sxemalari."""

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.base_schemas import DateTimeSchema


class CreateAuthorSchema(BaseModel):
    """Yangi muallif qo'shish so'rovi."""

    full_name: str = Field(min_length=2, max_length=150)


class UpdateAuthorSchema(BaseModel):
    """Muallifni qisman yangilash (PATCH) so'rovi.

    Barcha maydonlar ixtiyoriy; servis `exclude_unset=True` bilan faqat
    haqiqatda yuborilganlarini qo'llaydi.
    """

    full_name: str | None = Field(default=None, min_length=2, max_length=150)


class AuthorDetailSchema(DateTimeSchema):
    """Muallif haqidagi javob."""

    id: int
    full_name: str

    model_config = ConfigDict(from_attributes=True)
