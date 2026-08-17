from datetime import datetime
from pydantic import BaseModel


class DateTimeSchema(BaseModel):
    create_at: datetime
    update_at: datetime


class TokenSchema(BaseModel):
    access_token: str
    token_type: str = "bearer"
