from pydantic import BaseModel, Field, ConfigDict
from src.schemas.base_schemas import DateTimeSchema


class CreateBookschema(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    publish_year: int | None = Field(
        default=None,
        ge=1000,
        le=2100
    )
    is_available: bool = Field(True)
    author_id: int = Field(gt=0)


class UpdateBookschema(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    publish_year: int | None = Field(
        default=None,
        ge=1000,
        le=2100
    )


class BookDetailSchema(BaseModel, DateTimeSchema):
    title: str
    publish_year: int | None
    is_available: bool
    author_id: int

    model_config = ConfigDict(from_attributes=True)
    

