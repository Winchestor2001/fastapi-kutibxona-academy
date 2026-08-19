"""Ijara (kitob berish/qaytarish) modeli."""

from typing import TYPE_CHECKING
from datetime import datetime
from sqlalchemy import ForeignKey, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database.base import Base

if TYPE_CHECKING:
    from src.database.models.member import Members
    from src.database.models.book import Books


class Loans(Base):
    """Bitta kitobning bitta a'zoga berilgani haqidagi yozuv.

    `return_at is None` bo'lsa — ijara hali aktiv, kitob qaytarilmagan.
    Yozuv o'chirilmaydi: qaytarilgandan keyin ham tarix sifatida qoladi,
    shuning uchun ikkala FK ham `RESTRICT` bilan himoyalangan.

    `TimestampMixin` ishlatilmaydi — bu yerda vaqtning ma'nosi boshqa
    (`loan_at` / `return_at`), texnik `created_at` emas.
    """

    __tablename__ = "loans"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    book_id: Mapped[int] = mapped_column(
        ForeignKey("books.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id", ondelete="RESTRICT"),
        nullable=False, index=True
    )
    loan_at: Mapped[datetime] = mapped_column(
        server_default=text("TIMEZONE('utc', now())"),
        nullable=False
        )
    return_at: Mapped[datetime | None]

    book: Mapped["Books"] = relationship(back_populates="loans")
    member: Mapped["Members"] = relationship(back_populates="loans")
