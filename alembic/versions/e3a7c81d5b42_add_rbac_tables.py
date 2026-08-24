"""add rbac tables (roles, permissions, role_permissions, admin_roles)

Revision ID: e3a7c81d5b42
Revises: cf89f5e5f013
Create Date: 2026-08-24 00:00:00.000000

Jadvallar bilan birga boshlang'ich rollar va ruxsatlar ham shu yerda
yoziladi. Nega alohida "seed" skripti emas?

    `alembic upgrade head` dan keyin tizim darrov ishlaydigan holatda
    bo'lishi kerak. Agar rollar bo'sh qolsa, hech bir admin
    `require_permission` dan o'ta olmaydi va tizim o'zini o'zi qulflab
    qo'yadi — buni faqat bazaga qo'lda kirib tuzatish mumkin bo'lardi.

Diqqat: bu fayl `src.core.permissions` ni import QILMAYDI, ruxsat kodlari
qo'lda takrorlanadi. Migratsiya — tarixiy hujjat: u yozilgan paytdagi
holatni ifodalaydi. Enum'dan import qilinsa, kelajakda kimdir enum
qiymatini o'zgartirgan zahoti bu eski migratsiya boshqa muhitda boshqacha
natija berib qolardi.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "e3a7c81d5b42"
down_revision: Union[str, Sequence[str], None] = "cf89f5e5f013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


PERMISSIONS: list[tuple[str, str]] = [
    ("author:write", "Muallif qo'shish va tahrirlash"),
    ("author:delete", "Muallifni o'chirish"),
    ("book:write", "Kitob qo'shish, tahrirlash, rasm va fayl biriktirish"),
    ("book:delete", "Kitobni o'chirish"),
    ("loan:read:all", "Barcha a'zolarning ijaralarini ko'rish"),
    ("admin:manage", "Adminlarni yaratish, tahrirlash va o'chirish"),
    ("role:read", "Rollar ro'yxatini ko'rish"),
    ("role:write", "Rol yaratish, tahrirlash va ruxsat biriktirish"),
    ("role:delete", "Rolni o'chirish"),
    ("role:assign", "Adminga rol biriktirish va olib tashlash"),
    ("permission:read", "Mavjud ruxsatlar ro'yxatini ko'rish"),
]

ROLES: dict[str, dict] = {
    "SUPERADMIN": {
        "description": "Tizimning to'liq egasi — barcha ruxsatlarga ega.",
        "is_protected": True,
        "permissions": [code for code, _ in PERMISSIONS],
    },
    "LIBRARIAN": {
        "description": "Kutubxonachi — kitob va mualliflar bilan to'liq ishlaydi.",
        "is_protected": False,
        "permissions": [
            "author:write",
            "author:delete",
            "book:write",
            "book:delete",
            "loan:read:all",
        ],
    },
    "MODERATOR": {
        "description": "Moderator — qo'shadi va tahrirlaydi, lekin o'chira olmaydi.",
        "is_protected": False,
        "permissions": [
            "author:write",
            "book:write",
            "loan:read:all",
        ],
    },
}


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("is_protected", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("TIMEZONE('utc', now())"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("TIMEZONE('utc', now())"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_roles_name"), "roles", ["name"], unique=True)

    op.create_table(
        "permissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=100), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("TIMEZONE('utc', now())"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("TIMEZONE('utc', now())"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_permissions_code"), "permissions", ["code"], unique=True
    )

    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.Column("permission_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["permission_id"], ["permissions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("role_id", "permission_id"),
    )

    op.create_table(
        "admin_roles",
        sa.Column("admin_id", sa.Integer(), nullable=False),
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.Column(
            "granted_at",
            sa.DateTime(),
            server_default=sa.text("TIMEZONE('utc', now())"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["admin_id"], ["admins.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("admin_id", "role_id"),
    )

    _seed()


def _seed() -> None:
    """Boshlang'ich ruxsatlar, rollar va ularning bog'lanishini yozadi."""
    # ORM modeli emas, `sa.table()` bilan yengil tavsif ishlatiladi — shunda
    # migratsiya modelning kelajakdagi ko'rinishiga bog'lanib qolmaydi.
    permissions_table = sa.table(
        "permissions",
        sa.column("id", sa.Integer),
        sa.column("code", sa.String),
        sa.column("description", sa.String),
    )
    roles_table = sa.table(
        "roles",
        sa.column("id", sa.Integer),
        sa.column("name", sa.String),
        sa.column("description", sa.String),
        sa.column("is_protected", sa.Boolean),
    )
    role_permissions_table = sa.table(
        "role_permissions",
        sa.column("role_id", sa.Integer),
        sa.column("permission_id", sa.Integer),
    )
    admin_roles_table = sa.table(
        "admin_roles",
        sa.column("admin_id", sa.Integer),
        sa.column("role_id", sa.Integer),
    )
    admins_table = sa.table("admins", sa.column("id", sa.Integer))

    op.bulk_insert(
        permissions_table,
        [{"code": code, "description": text} for code, text in PERMISSIONS],
    )
    op.bulk_insert(
        roles_table,
        [
            {
                "name": name,
                "description": data["description"],
                "is_protected": data["is_protected"],
            }
            for name, data in ROLES.items()
        ],
    )

    # `id` lar avtoinkrement bo'lgani uchun oldindan ma'lum emas — bog'lovchi
    # jadvalni to'ldirishdan oldin ular bazadan o'qib olinadi.
    connection = op.get_bind()
    permission_ids = dict(
        connection.execute(
            sa.select(permissions_table.c.code, permissions_table.c.id)
        ).all()
    )
    role_ids = dict(
        connection.execute(
            sa.select(roles_table.c.name, roles_table.c.id)
        ).all()
    )

    op.bulk_insert(
        role_permissions_table,
        [
            {"role_id": role_ids[name], "permission_id": permission_ids[code]}
            for name, data in ROLES.items()
            for code in data["permissions"]
        ],
    )

    # Migratsiyagacha mavjud bo'lgan adminlar RBAC'da "ko'r" qolmasligi kerak:
    # ularda hech qanday rol bo'lmasa, ertadan boshlab hech qanday boshqaruv
    # amalini bajara olmay qolardi. Shuning uchun ularga SUPERADMIN beriladi.
    existing_admin_ids = [
        row[0] for row in connection.execute(sa.select(admins_table.c.id)).all()
    ]

    if existing_admin_ids:
        op.bulk_insert(
            admin_roles_table,
            [
                {"admin_id": admin_id, "role_id": role_ids["SUPERADMIN"]}
                for admin_id in existing_admin_ids
            ],
        )


def downgrade() -> None:
    """Downgrade schema."""
    # Bog'lovchi jadvallar avval — ular asosiy jadvallarga tashqi kalit bilan
    # bog'langan.
    op.drop_table("admin_roles")
    op.drop_table("role_permissions")
    op.drop_index(op.f("ix_permissions_code"), table_name="permissions")
    op.drop_table("permissions")
    op.drop_index(op.f("ix_roles_name"), table_name="roles")
    op.drop_table("roles")
