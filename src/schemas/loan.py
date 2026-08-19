"""Ijara uchun so'rov va javob sxemalari."""

from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict


class CreateLoanSchema(BaseModel):
    """Kitobni ijaraga olish so'rovi.

    `member_id` bu yerda yo'q — u tokendan olinadi. Aks holda istalgan
    foydalanuvchi boshqa a'zo nomidan kitob olishi mumkin bo'lardi.
    """

    book_id: int = Field(gt=0)


class LoanDetailSchema(BaseModel):
    """Ijara yozuvi haqidagi javob.

    `return_at is None` — ijara hali aktiv.
    """

    id: int
    book_id: int
    member_id: int
    loan_at: datetime
    return_at: datetime | None

    model_config = ConfigDict(from_attributes=True)
