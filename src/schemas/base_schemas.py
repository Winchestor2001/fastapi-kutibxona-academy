"""Bir necha modul bo'ylab qayta ishlatiladigan umumiy sxemalar."""

from datetime import datetime
from pydantic import BaseModel


class DateTimeSchema(BaseModel):
    """`TimestampMixin` ustunlarini javobga chiqaradigan asosiy sxema.

    Maydon nomlari ORM ustunlari bilan bir xil bo'lishi shart — pydantic
    `from_attributes` rejimida obyektdan aynan shu nomlar bo'yicha o'qiydi.

    Meros olishda shu klass birinchi turishi kerak
    (`class X(DateTimeSchema)` yoki `class X(DateTimeSchema, BaseModel)`);
    `class X(BaseModel, DateTimeSchema)` yozilsa MRO xatosi chiqadi.
    """

    created_at: datetime
    updated_at: datetime


class TokenSchema(BaseModel):
    """Login / register / refresh javobidagi token juftligi."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenSchema(BaseModel):
    """`POST /members/refresh` so'rovining tanasi."""

    refresh_token: str
