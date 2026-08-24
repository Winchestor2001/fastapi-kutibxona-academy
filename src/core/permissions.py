"""Ruxsat kodlari va ularni tekshirish yordamchisi (RBAC).

Bu fayl — tizimda mavjud bo'lgan **barcha** ruxsatlarning yagona ro'yxati.
Kod ichida ruxsat nomini satr sifatida yozish o'rniga shu enum ishlatiladi:
xato yozilgan satr faqat ish vaqtida, ruxsat hech qachon topilmagani uchun
"hamma joyda 403" ko'rinishida bilinardi; enum'da esa xato darrov
`AttributeError` beradi.

Nomlash konvensiyasi — `resurs:amal`, kerak bo'lganda `resurs:amal:qamrov`:

    book:write        kitob qo'shish va tahrirlash
    book:delete       kitobni o'chirish
    loan:read:all     faqat o'zining emas, barcha ijaralarni o'qish

Nega o'chirish alohida ruxsat? Chunki "qo'shish" xatosini orqaga qaytarish
oson, "o'chirish" xatosini esa — yo'q. Shuning uchun moderator kitob qo'sha
oladi, lekin o'chira olmaydi.

Diqqat: bu yerga yangi qiymat qo'shish yetarli emas — u bazaga ham
tushishi kerak (yangi Alembic migratsiyasi orqali), aks holda enum'da bor,
lekin hech bir rolga biriktirib bo'lmaydigan "o'lik" ruxsat paydo bo'ladi.
"""

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # Faqat tip belgisi uchun — ish vaqtida import bo'lmaydi, shuning uchun
    # `core` qatlami `database` qatlamiga bog'lanib qolmaydi.
    from src.database.models import Admins


class Permission(StrEnum):
    """Tizimdagi barcha ruxsat kodlari.

    `StrEnum` (Python 3.11+) — a'zolari bir vaqtning o'zida haqiqiy `str`.
    Shu sababli uni Pydantic sxemasida maydon turi sifatida ishlatsa
    bo'ladi: noto'g'ri kod servisga yetib bormasdan, so'rov darajasida 422
    bilan rad etiladi. Bazaga esa oddiy satr bo'lib yoziladi.
    """

    AUTHOR_WRITE = "author:write"
    AUTHOR_DELETE = "author:delete"

    BOOK_WRITE = "book:write"
    BOOK_DELETE = "book:delete"

    LOAN_READ_ALL = "loan:read:all"

    ADMIN_MANAGE = "admin:manage"

    ROLE_READ = "role:read"
    ROLE_WRITE = "role:write"
    ROLE_DELETE = "role:delete"
    ROLE_ASSIGN = "role:assign"

    PERMISSION_READ = "permission:read"


# Himoyalangan rol nomi. `RoleService` da imtiyoz eskalatsiyasini to'sish
# uchun kerak: bu rolni faqat shu rolga ega admin bera oladi.
SUPERADMIN_ROLE = "SUPERADMIN"


def admin_has_permission(admin: "Admins", code: str) -> bool:
    """Adminda berilgan ruxsat bor-yo'qligini aytadi.

    Bu funksiyada birorta ham SQL so'rovi yo'q. `Admins.roles` va
    `Roles.permissions` modellarda `lazy="selectin"` bilan e'lon qilingan,
    ya'ni admin bazadan o'qilgan paytda uning rollari va ruxsatlari ham
    birga yuklanib bo'lgan.

    Args:
        admin: Autentifikatsiyadan o'tgan admin.
        code: Tekshirilayotgan ruxsat kodi (`Permission` a'zosi yoki satr).

    Returns:
        Adminning rollaridan kamida bittasida shu ruxsat bo'lsa — `True`.
    """
    return any(
        permission.code == code
        for role in admin.roles
        for permission in role.permissions
    )


def admin_has_role(admin: "Admins", name: str) -> bool:
    """Adminda berilgan nomli rol bor-yo'qligini aytadi.

    Odatda ruxsat bo'yicha tekshirish afzal (`admin_has_permission`), chunki
    u kodni aniq rol nomiga bog'lab qo'ymaydi. Lekin bitta joyda aynan rol
    kerak: himoyalangan `SUPERADMIN` rolini kimga berish mumkinligini
    hal qilishda — bu qaror ruxsat emas, maqom masalasi.
    """
    return any(role.name == name for role in admin.roles)
