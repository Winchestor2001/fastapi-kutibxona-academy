"""Rol va ruxsat modellari (RBAC).

Avtorizatsiya uchta tushuncha ustiga quriladi:

* **Admin**      — kim (allaqachon `Admins` jadvalida);
* **Rol**        — lavozim, masalan `LIBRARIAN`;
* **Ruxsat**     — bitta aniq amal, masalan `book:write`.

Admin va rol orasida ham, rol va ruxsat orasida ham "ko'p-ko'pga"
bog'lanish bor: bitta adminda bir nechta rol bo'lishi mumkin, bitta rol
esa bir nechta adminga berilgan bo'ladi. Shuning uchun ikkita bog'lovchi
jadval kerak.

Bog'lovchi jadvallar ataylab Core `Table` sifatida yozilgan, alohida ORM
klass emas: ularning o'zida mustaqil "shaxsi" yo'q — faqat ikkita tashqi
kalitni bog'laydi. Ular uchun repozitoriy ham, sxema ham, endpoint ham
kerak emas.
"""

from sqlalchemy import Column, DateTime, ForeignKey, String, Table, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database.base import Base, TimestampMixin


# Rol qanday ruxsatlarga ega. Rol yoki ruxsat o'chirilsa, ularni bog'lovchi
# qatorlar ham o'chib ketishi kerak — shuning uchun `ondelete="CASCADE"`.
role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column(
        "role_id",
        ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "permission_id",
        ForeignKey("permissions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


# Adminga qaysi rollar berilgan.
#
# `granted_at` — rol qachon berilgani. "Kim bergani" ustuni ataylab yo'q:
# u bo'lsa bu jadvalda `admins.id` ga ikkita tashqi kalit bo'lardi va
# SQLAlchemy `secondary=admin_roles` uchun qaysi ustun bo'yicha bog'lashni
# aniqlay olmay, `AmbiguousForeignKeysError` berardi. Kim bergani
# `RoleService` da logga yoziladi — audit uchun shu yetarli.
admin_roles = Table(
    "admin_roles",
    Base.metadata,
    Column(
        "admin_id",
        ForeignKey("admins.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "role_id",
        ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "granted_at",
        DateTime(),
        server_default=text("TIMEZONE('utc', now())"),
        nullable=False,
    ),
)


class Roles(TimestampMixin, Base):
    """Boshqaruv panelidagi rol — ruxsatlar to'plamiga berilgan nom.

    Rol tushunchasi shuning uchun kerak: har bir adminga ruxsatlarni
    bittalab berish o'rniga, bir marta "kutubxonachi nima qila oladi"
    degan to'plam tuziladi va u o'nlab adminlarga qayta ishlatiladi.
    Kutubxonachilarning huquqi o'zgarsa — bitta rol tahrirlanadi, hamma
    adminlar bir vaqtda yangi holatga o'tadi.

    `is_protected` — `SUPERADMIN` kabi tizim uchun hayotiy muhim rollarni
    o'chirishdan va oxirgi egasini yo'qotishdan himoya qiladi. Himoya rol
    nomi bo'yicha emas, alohida bayroq bo'yicha ishlaydi: nom o'zgartirib
    yuborilsa ham himoya joyida qoladi.
    """

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True
    )
    description: Mapped[str | None] = mapped_column(
        String(255),
        default=None
    )
    is_protected: Mapped[bool] = mapped_column(default=False)

    # `lazy="selectin"` — bu yerda tanlov emas, zarurat.
    #
    # Ruxsat tekshiruvi (`require_permission`) `role.permissions` ga tegadi.
    # Standart `lazy="select"` bilan bu murojaat async kontekstda yangi SQL
    # so'rovini boshlashga urinadi va `MissingGreenlet` bilan qulaydi. Har
    # bir repo metodida `selectinload()` yozib chiqish ham yechim, lekin uni
    # bitta joyda unutish kifoya. Model darajasida yozilsa — unutib bo'lmaydi.
    #
    # Teskari tomon (`Permissions.roles`) ataylab yozilmagan: ikki tomonlama
    # bo'lsa, selectin yuklash sikl hosil qilardi (rol -> ruxsat -> rol -> ...).
    permissions: Mapped[list["Permissions"]] = relationship(
        secondary=role_permissions,
        lazy="selectin",
    )


class Permissions(TimestampMixin, Base):
    """Bitta atomik ruxsat, masalan `book:write`.

    Nomlash konvensiyasi — `resource:action`, kerak bo'lganda
    `resource:action:scope` (`loan:read:all`). Bu shakl kodni o'qiganda
    ham, bazadagi qatorni ko'rganda ham izohsiz tushunarli bo'ladi.

    Bu jadval deyarli o'zgarmaydi: yangi qator faqat kodga yangi
    `require_permission(...)` chaqiruvi qo'shilganda, mos migratsiya bilan
    paydo bo'ladi. Shuning uchun ruxsat yaratish/o'chirish API'si yo'q —
    ular faqat o'qiladi. Bazada bor, lekin kodda ishlatilmaydigan ruxsat
    hech qanday amalga ta'sir qilmaydi, ya'ni foydasiz yozuv bo'lardi.
    """

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True
    )
    description: Mapped[str | None] = mapped_column(
        String(255),
        default=None
    )
