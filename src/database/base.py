"""SQLAlchemy deklarativ asos va umumiy mixin'lar."""
import re
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, declared_attr


class Base(DeclarativeBase):
    """Barcha ORM modellari uchun asosiy klass.

    Alembic autogenerate ham aynan shu klassning `metadata` sini o'qiydi,
    shuning uchun har bir yangi model shu klassdan meros olishi shart.
    """

    @declared_attr
    def __tablename__(cls):
        return re.sub(
            r"(?<!^)(?=[A-Z])",
            "_",
            cls.__name__
        ).lower()

    def __repr__(self):
        """
        <ClassName(id=<int>)>
        """
        return (
            f"<{self.__class__.__name__}"
            f"(id={getattr(self, 'id', None)})>"
        )


class TimestampMixin:
    """Jadvalga `created_at` / `updated_at` ustunlarini qo'shadi.

    Qiymatlar baza tomonida hisoblanadi (`TIMEZONE('utc', now())`), shuning
    uchun ular timezone'siz UTC ko'rinishida saqlanadi.
    """

    created_at: Mapped[datetime] = mapped_column(
        server_default=text("TIMEZONE('utc', now())"),
        nullable=False
        )
    
    updated_at: Mapped[datetime] = mapped_column(
        server_default=text("TIMEZONE('utc', now())"),
        onupdate=text("TIMEZONE('utc', now())"),
        nullable=False
        )
