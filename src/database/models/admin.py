"""Administrator modeli."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from src.database.base import Base, TimestampMixin


class Admins(TimestampMixin, Base):
    """Boshqaruv paneli foydalanuvchisi.

    A'zolardan (`Members`) ataylab alohida jadvalda saqlanadi: rollari,
    autentifikatsiya usuli va hayot sikli butunlay boshqacha. Bitta jadvalga
    `is_admin` bayrog'i qo'yish — bitta xato `WHERE` shartida oddiy
    foydalanuvchini admin qilib qo'yish xavfini tug'diradi.

    Autentifikatsiya HTTP Basic orqali: `username` + `password`. Bazada esa,
    a'zolardagi kabi, faqat parol hash'i saqlanadi.
    """

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True
    )
    full_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )
    password: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )
    # `False` bo'lsa — Basic Auth 403 qaytaradi, hisobni o'chirmasdan bloklash.
    is_active: Mapped[bool] = mapped_column(default=True)
