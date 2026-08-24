"""Birinchi adminni yaratish skripti.

Nega API orqali emas?
    `POST /admins` mavjud admin talab qiladi — ya'ni "tovuq va tuxum"
    muammosi bor: birinchi adminni yaratish uchun admin kerak. Uni ochiq
    endpoint qilib qo'yish esa xavfli: "adminlar bo'lmasa ruxsat ber"
    degan shart ikki bir vaqtdagi so'rov uchun ham rost bo'lib qolishi
    va begona odam o'zini admin qilib olishi mumkin.

    Shuning uchun birinchi admin serverga kirish huquqi bor odam tomonidan
    qo'lda yaratiladi. Bu — Django'dagi `createsuperuser` bilan bir xil g'oya.

Skript adminga darrov `SUPERADMIN` rolini ham biriktiradi. Bu — "tovuq va
tuxum" muammosining ikkinchi ko'rinishi: RBAC joriy qilingandan keyin
rolsiz admin `require_permission()` tekshiruvlarining birortasidan o'ta
olmaydi, ya'ni tizimga kira oladi-yu, hech narsa qila olmaydi. Rolni esa
faqat mavjud SUPERADMIN bera oladi — demak birinchisi shu yerda
berilmasa, uni hech kim bera olmaydi.

Ishga tushirish (loyiha ildizidan):

    python -m scripts.create_admin
    python -m scripts.create_admin --username admin --full-name "Bosh admin"

Parol hech qachon argument sifatida so'ralmaydi: u shell tarixiga
(`~/.zsh_history`) va `ps` chiqishiga tushib qolardi.
"""

import argparse
import asyncio
import getpass
import sys

from src.core.exceptions import ConflictError
from src.core.permissions import SUPERADMIN_ROLE
from src.database.session import session_factory
from src.repositories.admin import AdminRepo
from src.repositories.role import RoleRepo
from src.schemas.admin import CreateAdminSchema
from src.services.admin_service import AdminService


def _parse_args() -> argparse.Namespace:
    """Buyruq qatori argumentlarini o'qiydi."""
    parser = argparse.ArgumentParser(
        description="Kutubxona API uchun yangi admin yaratadi."
    )
    parser.add_argument("--username", help="Admin login (kiritilmasa so'raladi)")
    parser.add_argument("--full-name", help="Admin F.I.Sh. (kiritilmasa so'raladi)")
    return parser.parse_args()


def _ask_password() -> str:
    """Parolni ekranda ko'rsatmasdan ikki marta so'raydi."""
    password = getpass.getpass("Parol: ")
    confirm = getpass.getpass("Parolni takrorlang: ")

    if password != confirm:
        sys.exit("Xato: parollar mos kelmadi.")

    return password


async def main() -> None:
    """Admin ma'lumotlarini so'rab, uni bazaga yozadi."""
    args = _parse_args()

    username = args.username or input("Login: ").strip()
    full_name = args.full_name or input("F.I.Sh.: ").strip()
    password = _ask_password()

    # Validatsiya (uzunlik, ruxsat etilgan belgilar) API'dagi bilan bir xil
    # bo'lishi uchun aynan o'sha Pydantic sxemasi ishlatiladi.
    data = CreateAdminSchema(
        username=username,
        full_name=full_name,
        password=password,
    )

    service = AdminService(admin_repo=AdminRepo())
    role_repo = RoleRepo()

    async with session_factory() as session:
        # Rol adminni yaratishdan OLDIN tekshiriladi: migratsiyalar
        # bajarilmagan bo'lsa, hech narsa yozilmasin. Aks holda bazada
        # rolsiz, ya'ni foydasiz admin qolib ketardi.
        role = await role_repo.get_by_name(session=session, name=SUPERADMIN_ROLE)

        if role is None:
            sys.exit(
                f"Xato: '{SUPERADMIN_ROLE}' roli topilmadi. "
                "Avval `alembic upgrade head` ni bajaring."
            )

        try:
            admin = await service.create(session=session, data=data)
        except ConflictError as exc:
            sys.exit(f"Xato: {exc.detail}")

        await role_repo.assign_role_to_admin(
            session=session, admin_id=admin.id, role_id=role.id
        )
        await session.commit()

    print(
        f"Admin yaratildi: id={admin.id}, username={admin.username}, "
        f"rol={SUPERADMIN_ROLE}"
    )


if __name__ == "__main__":
    asyncio.run(main())
