"""Administrator uchun so'rov va javob sxemalari."""

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.base_schemas import DateTimeSchema
from src.schemas.role import RoleSummarySchema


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
    """Admin haqidagi javob — parol hash'isiz.

    `roles` adminning nima qila olishini ko'rsatadi. U modelda
    `lazy="selectin"` bilan e'lon qilingani uchun bu yerda qo'shimcha
    so'rov kelib chiqmaydi: rollar admin o'qilgan paytda birga yuklangan.
    """

    id: int
    username: str
    full_name: str
    is_active: bool
    roles: list[RoleSummarySchema] = []

    model_config = ConfigDict(from_attributes=True)
