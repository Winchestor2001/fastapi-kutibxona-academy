"""Kitob modeli."""

from typing import TYPE_CHECKING
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from src.database.models.author import Authors
    from src.database.models.loan import Loans


class Books(TimestampMixin, Base):
    """Kutubxonadagi kitob nusxasi.

    `is_available` — kitob hozir javonda yoki yo'qligini bildiradi. Uni
    `LoanService` boshqaradi: ijaraga berishda `False`, qaytarishda `True`
    bo'ladi.
    """

    __tablename__ = "books"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(
        String(255), 
        nullable=False,
        index=True
    )
    publish_year: Mapped[int | None]
    is_available: Mapped[bool] = mapped_column(default=True)

    author_id: Mapped[int] = mapped_column(
        ForeignKey("authors.id", ondelete="CASCADE"), 
        nullable=False, 
        index=True
    )
    author: Mapped["Authors"] = relationship(
        back_populates="books",
    )

    loans: Mapped[list["Loans"]] = relationship(back_populates="book")
