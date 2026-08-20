"""add book image and file columns

Revision ID: cf89f5e5f013
Revises: d7b2c0f4a915
Create Date: 2026-08-20 20:16:07.261303

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "cf89f5e5f013"
down_revision: Union[str, Sequence[str], None] = "d7b2c0f4a915"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Kitobga muqova rasmi va fayl uchun ustunlar qo'shadi.

    Ustunlarda faylning o'zi emas, `media/` papkasiga nisbatan yo'l
    saqlanadi. Ikkalasi ham `nullable`: mavjud kitoblarda fayl yo'q va
    yangi kitob ham fayl biriktirmasdan qo'shilishi mumkin.
    """
    op.add_column(
        "books", sa.Column("image_path", sa.String(length=255), nullable=True)
    )
    op.add_column(
        "books", sa.Column("file_path", sa.String(length=255), nullable=True)
    )


def downgrade() -> None:
    """Ustunlarni olib tashlaydi.

    Diqqat: bu faqat bazadagi yo'llarni o'chiradi, `media/` papkasidagi
    fayllar joyida qoladi va ularga hech qanday ishora qolmaydi. Kerak
    bo'lsa, papka qo'lda tozalanadi.
    """
    op.drop_column("books", "file_path")
    op.drop_column("books", "image_path")
