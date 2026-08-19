"""unique author full_name

Revision ID: c4e1f9a72b30
Revises: b5871a766965
Create Date: 2026-08-19 00:00:00.000000

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4e1f9a72b30"
down_revision: Union[str, Sequence[str], None] = "b5871a766965"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_index(op.f("ix_authors_full_name"), table_name="authors")
    op.create_index(
        op.f("ix_authors_full_name"), "authors", ["full_name"], unique=True
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_authors_full_name"), table_name="authors")
    op.create_index(
        op.f("ix_authors_full_name"), "authors", ["full_name"], unique=False
    )
