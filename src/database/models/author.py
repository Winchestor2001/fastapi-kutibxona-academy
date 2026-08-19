"""Muallif modeli."""

from typing import TYPE_CHECKING
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    # Faqat tip tekshiruvi uchun — runtime'da aylanma import bo'lmasligi uchun.
    from src.database.models.book import Books


class Authors(TimestampMixin, Base):
    """Kitob muallifi.

    `full_name` unikal: servis qatlami ham uni takrorlanmas deb hisoblaydi,
    lekin ikkita bir vaqtda kelgan so'rov tekshiruvdan birga o'tib ketishi
    mumkin — dublikatni faqat baza cheklovi to'xtata oladi.
    """

    __tablename__ = "authors"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(
        String(150), 
        nullable=False,
        unique=True,
        index=True
    )
    # Muallif o'chirilsa uning kitoblari ham o'chadi.
    books: Mapped[list["Books"]] = relationship(
        back_populates="author",
        cascade="all, delete-orphan"
    )
