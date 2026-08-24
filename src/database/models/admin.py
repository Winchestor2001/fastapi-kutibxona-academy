"""Administrator modeli."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database.base import Base, TimestampMixin
from src.database.models.role import Roles, admin_roles


class Admins(TimestampMixin, Base):
    """Boshqaruv paneli foydalanuvchisi.

    A'zolardan (`Members`) ataylab alohida jadvalda saqlanadi: rollari,
    autentifikatsiya usuli va hayot sikli butunlay boshqacha. Bitta jadvalga
    `is_admin` bayrog'i qo'yish — bitta xato `WHERE` shartida oddiy
    foydalanuvchini admin qilib qo'yish xavfini tug'diradi.

    Autentifikatsiya HTTP Basic orqali: `username` + `password`. Bazada esa,
    a'zolardagi kabi, faqat parol hash'i saqlanadi.

    Admin nima qila olishi esa `roles` orqali aniqlanadi — jadvalda alohida
    `role` ustuni yo'q. Sabab `src/database/models/role.py` da tushuntirilgan.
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

    # Basic Auth har bir so'rovda adminni bazadan qaytadan o'qiydi, ruxsat
    # tekshiruvi esa darrov `admin.roles` ga tegadi — shuning uchun rollar
    # (va ular orqali ruxsatlar) admin bilan birga, o'sha zahoti yuklanishi
    # kerak. `lazy="selectin"` buni kafolatlaydi: qo'shimcha ikkita `IN`
    # so'rovi, rollar soni qancha bo'lishidan qat'i nazar. Bu N+1 emas.
    roles: Mapped[list["Roles"]] = relationship(
        secondary=admin_roles,
        lazy="selectin",
    )
