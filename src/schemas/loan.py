from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict


class CreateLoanSchema(BaseModel):
    book_id: int = Field(gt=0)
    member_id: int = Field(gt=0)


class LoanDetailSchema(BaseModel):
    id: int
    book_id: int
    member_id: int
    loan_at: datetime
    return_at: datetime

    model_config = ConfigDict(from_attributes=True)
