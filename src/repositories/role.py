"""Rollar, ruxsatlar va ularning bog'lanishlari bilan ishlovchi repozitoriy.

Boshqa repozitoriylardagi kabi: faqat SQL, `commit` yo'q, biznes qoidalari
yo'q. Ular `RoleService` da.

Bu yerda uchta jadval bilan ishlanadi: `roles`, `permissions` va ikkita
bog'lovchi jadval (`role_permissions`, `admin_roles`). Bog'lovchi jadvallar
uchun ORM klass yo'q, shuning uchun ularga to'g'ridan-to'g'ri Core
`insert()`/`delete()` bilan murojaat qilinadi.

Alohida `PermissionRepo` yasalmadi: ruxsatlar API orqali yaratilmaydi —
ular faqat migratsiya bilan qo'shiladi, chunki yangi ruxsat kodda unga
tayanadigan `require_permission()` chaqiruvi paydo bo'lgandagina ma'noga
ega bo'ladi. Bu yerda ular faqat o'qiladi.
"""

from sqlalchemy import delete, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import Permissions, Roles, admin_roles, role_permissions


class RoleRepo:
    """`roles` / `permissions` va bog'lovchi jadvallar uchun amallar."""

    # --- Rollar ---------------------------------------------------------

    async def create(self, session: AsyncSession, data: Roles) -> Roles:
        """Yangi rolni sessiyaga qo'shadi va ID olish uchun `flush` qiladi."""
        session.add(data)
        await session.flush()

        return data

    async def get_by_id(self, session: AsyncSession, role_id: int) -> Roles | None:
        """ID bo'yicha rolni qaytaradi, topilmasa `None`.

        Rolning ruxsatlari `lazy="selectin"` tufayli birga yuklanadi —
        bu yerda `selectinload()` yozish shart emas.
        """
        stmt = select(Roles).where(Roles.id == role_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_name(self, session: AsyncSession, name: str) -> Roles | None:
        """Nom bo'yicha rolni qaytaradi; `name` bazada unikal."""
        stmt = select(Roles).where(Roles.name == name)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all(self, session: AsyncSession) -> list[Roles]:
        """Barcha rollarni nomi bo'yicha alifbo tartibida qaytaradi."""
        stmt = select(Roles).order_by(Roles.name)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def update(self, session: AsyncSession, data: Roles) -> Roles:
        """O'zgartirilgan rol obyektini bazaga yuboradi."""
        await session.flush()
        return data

    async def delete(self, session: AsyncSession, role: Roles) -> None:
        """Rolni o'chiradi.

        `admin_roles` va `role_permissions` dagi bog'lanishlar bazaning
        `ON DELETE CASCADE` qoidasi bo'yicha o'zi ketadi — adminlarning
        o'zlariga esa hech narsa qilinmaydi.
        """
        await session.delete(role)
        await session.flush()

    async def count_admins_with_role(self, session: AsyncSession, role_id: int) -> int:
        """Shu rolga ega adminlar sonini qaytaradi.

        `Roles.admins` relationship'i ataylab yasalmagan (ikki tomonlama
        `selectin` yuklash sikliga olib kelardi), shuning uchun son
        bog'lovchi jadvaldan to'g'ridan-to'g'ri sanaladi. Ayni paytda bu
        arzonroq ham: obyektlar umuman yuklanmaydi.
        """
        stmt = select(func.count()).where(admin_roles.c.role_id == role_id)
        result = await session.execute(stmt)
        return result.scalar_one()

    # --- Ruxsatlar ------------------------------------------------------

    async def get_all_permissions(self, session: AsyncSession) -> list[Permissions]:
        """Tizimdagi barcha ruxsatlarni kodi bo'yicha tartiblab qaytaradi."""
        stmt = select(Permissions).order_by(Permissions.code)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def get_permissions_by_codes(
        self, session: AsyncSession, codes: list[str]
    ) -> list[Permissions]:
        """Berilgan kodlarga mos ruxsatlarni qaytaradi.

        Topilmagan kod uchun xato bermaydi — natijaning uzunligi
        so'ralganidan kam bo'lishi mumkin. Buni tekshirish servisning ishi.
        """
        if not codes:
            return []

        stmt = select(Permissions).where(Permissions.code.in_(codes))
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def set_role_permissions(
        self, session: AsyncSession, role_id: int, permission_ids: list[int]
    ) -> None:
        """Rolning ruxsatlar to'plamini butunlay almashtiradi.

        Bitta `DELETE` va bitta `INSERT` — ORM kolleksiyasi
        (`role.permissions`) bilan ishlanmaydi. Sabab: kolleksiyani
        o'zgartirish uchun u avval yuklangan bo'lishi kerak va SQLAlchemy
        farqni o'zi hisoblab, bir nechta so'rov yuboradi. Bu yerda esa
        natija oldindan ma'lum, shuning uchun to'g'ridan-to'g'ri yozish
        soddaroq ham, tezroq ham.
        """
        await session.execute(
            delete(role_permissions).where(role_permissions.c.role_id == role_id)
        )

        if permission_ids:
            await session.execute(
                insert(role_permissions),
                [
                    {"role_id": role_id, "permission_id": permission_id}
                    for permission_id in permission_ids
                ],
            )

        await session.flush()

    # --- Adminga rol biriktirish ---------------------------------------

    async def has_grant(
        self, session: AsyncSession, admin_id: int, role_id: int
    ) -> bool:
        """Adminda shu rol allaqachon bor-yo'qligini aytadi."""
        stmt = select(admin_roles.c.admin_id).where(
            admin_roles.c.admin_id == admin_id,
            admin_roles.c.role_id == role_id,
        )
        result = await session.execute(stmt)
        return result.first() is not None

    async def assign_role_to_admin(
        self, session: AsyncSession, admin_id: int, role_id: int
    ) -> None:
        """Adminga rol biriktiradi."""
        await session.execute(
            insert(admin_roles).values(admin_id=admin_id, role_id=role_id)
        )
        await session.flush()

    async def revoke_role_from_admin(
        self, session: AsyncSession, admin_id: int, role_id: int
    ) -> None:
        """Admindan rolni olib tashlaydi."""
        await session.execute(
            delete(admin_roles).where(
                admin_roles.c.admin_id == admin_id,
                admin_roles.c.role_id == role_id,
            )
        )
        await session.flush()
