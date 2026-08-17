from typing import TYPE_CHECKING
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from src.database.models.book import Books


class Authors(TimestampMixin, Base):
    __tablename__ = "authors"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(
        String(150), 
        nullable=False,
        index=True
    )
    books: Mapped[list["Books"]] = relationship(
        back_populates="author",
        cascade="all, delete-orphan"
    )