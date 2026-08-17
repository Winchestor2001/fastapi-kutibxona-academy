from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, EmailStr

from src.schemas.base_schemas import DateTimeSchema


class CreateMemberSchema(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=4, max_length=32)


class LoginMemberSchema(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=32)


class MemberDetailSchema(DateTimeSchema, BaseModel):
    id: int
    full_name: str
    email: EmailStr
    is_active: bool
    create_at: datetime

    model_config = ConfigDict(from_attributes=True)
