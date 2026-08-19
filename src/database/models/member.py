"""Kutubxona a'zosi modeli."""

from typing import TYPE_CHECKING
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from src.database.models.loan import Loans


class Members(TimestampMixin, Base):
    """Ro'yxatdan o'tgan a'zo.

    `email` — login uchun ishlatiladigan unikal identifikator.
    `password` ustunida ochiq parol emas, balki uning hash'i saqlanadi
    (`src.core.security.hash_password`) va u hech qachon API javobiga
    chiqmasligi kerak — shuning uchun javoblar `MemberDetailSchema` orqali
    filtrlanadi.
    """

    __tablename__ = "members"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(
        String(150), 
        nullable=False,
        index=True
    )
    email: Mapped[str] = mapped_column(
        String(150),
        unique=True, 
        nullable=False,
        index=True
    )
    password: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )
    # `False` bo'lsa — login ham, mavjud token ham ishlamaydi (403).
    is_active: Mapped[bool] = mapped_column(default=True)

    loans: Mapped[list["Loans"]] = relationship(back_populates="member")
