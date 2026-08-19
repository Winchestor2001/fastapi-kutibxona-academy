"""A'zo (member) uchun so'rov va javob sxemalari."""

from pydantic import BaseModel, ConfigDict, Field, EmailStr

from src.schemas.base_schemas import DateTimeSchema


class CreateMemberSchema(BaseModel):
    """Ro'yxatdan o'tish so'rovi."""

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=4, max_length=32)


class LoginMemberSchema(BaseModel):
    """Login so'rovi."""

    email: EmailStr
    password: str = Field(min_length=4, max_length=32)


class MemberDetailSchema(DateTimeSchema):
    """A'zo haqidagi ommaviy ma'lumot.

    `password` ataylab yo'q — bu sxema `response_model` sifatida ORM
    obyektini filtrlaydi va parol hash'i javobga tushmasligini kafolatlaydi.
    """

    id: int
    full_name: str
    email: EmailStr
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
