from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.base_schemas import DateTimeSchema


class CreateAuthorSchema(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)


class UpdateAuthorSchema(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)


class AuthorDetailSchema(DateTimeSchema, BaseModel):
    id: int
    full_name: str
    create_at: datetime

    model_config = ConfigDict(from_attributes=True)
