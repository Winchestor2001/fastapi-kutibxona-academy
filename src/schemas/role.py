"""Rollar va ruxsatlar uchun so'rov va javob sxemalari."""

from pydantic import BaseModel, ConfigDict, Field

from src.core.permissions import Permission
from src.schemas.base_schemas import DateTimeSchema


class PermissionSchema(BaseModel):
    """Bitta ruxsat haqidagi javob."""

    id: int
    code: str
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)


class RoleSummarySchema(BaseModel):
    """Rolning qisqartirilgan ko'rinishi — boshqa javob ichiga qo'yish uchun.

    Admin javobida rolning to'liq ruxsatlar ro'yxatini takrorlash ortiqcha:
    bir necha rolli admin uchun javob bir necha barobar shishib ketardi.
    Kerak bo'lsa, batafsili `GET /roles` dan olinadi.
    """

    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class RoleDetailSchema(DateTimeSchema):
    """Rol haqidagi to'liq javob — ruxsatlari bilan."""

    id: int
    name: str
    description: str | None = None
    is_protected: bool
    permissions: list[PermissionSchema] = []

    model_config = ConfigDict(from_attributes=True)


class CreateRoleSchema(BaseModel):
    """Yangi rol yaratish so'rovi."""

    # Rol nomlari kodda ham ko'rinadi (`SUPERADMIN`), shuning uchun shakli
    # qat'iy cheklangan: faqat katta lotin harflari, raqam va pastki chiziq.
    # Bu bo'sh joy yoki registr farqi tufayli "SUPERADMIN" va "Superadmin"
    # kabi ikkita boshqa-boshqa rol paydo bo'lishining oldini oladi.
    name: str = Field(min_length=2, max_length=50, pattern=r"^[A-Z][A-Z0-9_]*$")
    description: str | None = Field(default=None, max_length=255)

    # Tur `list[str]` emas, `list[Permission]`: enum'da yo'q kod servisga
    # yetib bormaydi, FastAPI uni 422 bilan rad etadi va javobda mavjud
    # qiymatlar ro'yxatini ko'rsatadi.
    permission_codes: list[Permission] = Field(default_factory=list)


class UpdateRoleSchema(BaseModel):
    """Rolni qisman yangilash (PATCH) so'rovi.

    `name` bu yerda yo'q: rol nomi kodda tayanch nuqta bo'lib xizmat qiladi
    (`SUPERADMIN`), uni o'zgartirish tekshiruvlarni jimgina buzardi.

    `permission_codes` yuborilsa — to'plam **butunlay almashtiriladi**,
    qo'shilmaydi.
    """

    description: str | None = Field(default=None, max_length=255)
    permission_codes: list[Permission] | None = Field(default=None)
