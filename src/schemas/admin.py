"""Administrator uchun so'rov va javob sxemalari."""

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.base_schemas import DateTimeSchema


class CreateAdminSchema(BaseModel):
    """Yangi admin qo'shish so'rovi."""

    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=3, max_length=64)


class UpdateAdminSchema(BaseModel):
    """Adminni qisman yangilash (PATCH) so'rovi.

    `username` o'zgartirilmaydi — u autentifikatsiya identifikatori,
    o'zgarishi mavjud integratsiyalarni buzadi.
    """

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    password: str | None = Field(default=None, min_length=8, max_length=64)
    is_active: bool | None = Field(default=None)


class AdminDetailSchema(DateTimeSchema):
    """Admin haqidagi javob — parol hash'isiz."""

    id: int
    username: str
    full_name: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
