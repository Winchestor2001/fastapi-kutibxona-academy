"""Rollar va ruxsatlar bilan bog'liq biznes mantiq (RBAC).

Bu servis tizimga kim nima qila olishini boshqaradi, ya'ni u o'zi ham
xavfsizlik chegarasi hisoblanadi. Shuning uchun bu yerdagi har bir amal
logga yoziladi va bir nechta "qopqon" (guard) qo'yilgan — ular
`AdminService.delete()` dagi "o'zini o'chirolmaydi / oxirgi adminni
o'chirolmaydi" himoyalari bilan bir xil g'oyada:

    tizimni boshqaradigan kod tizimni ishlamay qoladigan holatga
    olib kelishiga yo'l qo'ymasligi kerak.

Eng muhim qopqon — **imtiyoz eskalatsiyasi** (privilege escalation) ga
qarshi. `role:assign` ruxsatiga ega, lekin o'zi SUPERADMIN bo'lmagan admin
himoyalangan rolni hech kimga — o'ziga ham — bera olmaydi. Aks holda
"rol biriktirish huquqi" amalda "cheksiz huquq" ga aylanardi: bunday admin
o'ziga SUPERADMIN berib, bir zumda hamma narsani qo'lga kiritardi.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from loggers import get_logger
from src.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from src.core.permissions import SUPERADMIN_ROLE, admin_has_role
from src.database.models import Admins, Permissions, Roles
from src.repositories.admin import AdminRepo
from src.repositories.role import RoleRepo
from src.schemas.role import CreateRoleSchema, UpdateRoleSchema

logger = get_logger(__name__)


class RoleService:
    """Rol yaratish, tahrirlash, o'chirish va adminga biriktirish."""

    def __init__(self, role_repo: RoleRepo, admin_repo: AdminRepo):
        self.role_repo = role_repo
        self.admin_repo = admin_repo

    # --- O'qish ---------------------------------------------------------

    async def get_all(self, session: AsyncSession) -> list[Roles]:
        """Barcha rollarni ruxsatlari bilan birga qaytaradi."""
        return await self.role_repo.get_all(session=session)

    async def get_by_id(self, session: AsyncSession, role_id: int) -> Roles:
        """ID bo'yicha rolni qaytaradi.

        Raises:
            NotFoundError: Bunday rol yo'q.
        """
        role = await self.role_repo.get_by_id(session=session, role_id=role_id)

        if role is None:
            raise NotFoundError("Role not found")

        return role

    async def get_all_permissions(self, session: AsyncSession) -> list[Permissions]:
        """Tizimdagi barcha ruxsatlar ro'yxati.

        Rol yaratayotgan admin qaysi kodlar mavjudligini shu endpoint
        orqali biladi — kodlarni hujjatdan ko'chirib yozish shart emas.
        """
        return await self.role_repo.get_all_permissions(session=session)

    # --- Yozish ---------------------------------------------------------

    async def create(
        self, session: AsyncSession, data: CreateRoleSchema, current_admin: Admins
    ) -> Roles:
        """Yangi rol yaratadi va unga ruxsatlarni biriktiradi.

        Raises:
            ConflictError: Shu nomli rol allaqachon bor.
            NotFoundError: Ruxsat kodlaridan biri bazada topilmadi.
        """
        existing = await self.role_repo.get_by_name(session=session, name=data.name)

        if existing:
            logger.warning("Rol yaratish rad etildi — nom band: %s", data.name)
            raise ConflictError("Role already exists")

        permissions = await self._resolve_permissions(
            session=session, codes=list(data.permission_codes)
        )

        try:
            role = Roles(name=data.name, description=data.description)
            role = await self.role_repo.create(session=session, data=role)

            await self.role_repo.set_role_permissions(
                session=session,
                role_id=role.id,
                permission_ids=[permission.id for permission in permissions],
            )

            await session.commit()
            await session.refresh(role)
        except Exception:
            await session.rollback()
            logger.error("Rol yaratishda xato: %s", data.name, exc_info=True)
            raise

        logger.info(
            "Yangi rol yaratildi: id=%s name=%s ruxsatlar=%s (yaratgan admin id=%s)",
            role.id,
            role.name,
            sorted(data.permission_codes),
            current_admin.id,
        )

        return role

    async def update(
        self,
        session: AsyncSession,
        role_id: int,
        data: UpdateRoleSchema,
        current_admin: Admins,
    ) -> Roles:
        """Rolni qisman yangilaydi.

        `permission_codes` yuborilgan bo'lsa, ruxsatlar to'plami butunlay
        almashtiriladi (qo'shilmaydi) — PATCH bo'lsa ham. Sabab: to'plamni
        "qo'shish" semantikasi bilan boshqarsa, ruxsatni olib tashlash uchun
        alohida endpoint kerak bo'lardi va rolning yakuniy holati so'rovga
        qarab noaniq bo'lib qolardi.

        `name` o'zgartirilmaydi (sxemada ham yo'q): rol nomi kodda
        `SUPERADMIN` kabi tayanch nuqta sifatida ishlatiladi.

        Raises:
            NotFoundError: Rol yoki ruxsat kodi topilmadi.
        """
        role = await self.get_by_id(session=session, role_id=role_id)
        payload = data.model_dump(exclude_unset=True)
        codes = payload.pop("permission_codes", None)

        permissions: list[Permissions] = []

        if codes is not None:
            permissions = await self._resolve_permissions(
                session=session, codes=list(codes)
            )

        try:
            for field, value in payload.items():
                setattr(role, field, value)

            role = await self.role_repo.update(session=session, data=role)

            if codes is not None:
                await self.role_repo.set_role_permissions(
                    session=session,
                    role_id=role.id,
                    permission_ids=[permission.id for permission in permissions],
                )

            await session.commit()
            await session.refresh(role)
        except Exception:
            await session.rollback()
            logger.error("Rolni yangilashda xato: id=%s", role_id, exc_info=True)
            raise

        logger.info(
            "Rol yangilandi: id=%s maydonlar=%s ruxsatlar=%s (o'zgartirgan admin id=%s)",
            role.id,
            sorted(payload),
            sorted(codes) if codes is not None else "tegilmadi",
            current_admin.id,
        )

        return role

    async def delete(
        self, session: AsyncSession, role_id: int, current_admin: Admins
    ) -> None:
        """Rolni o'chiradi.

        Himoyalangan rol (`is_protected`) o'chirilmaydi. Tekshiruv nom
        bo'yicha emas, aynan shu ustun bo'yicha: nom o'zgarsa ham himoya
        joyida qoladi.

        Rolga ega adminlar bloklanmaydi — ularning hisoblari va boshqa
        rollari saqlanadi, faqat shu rol bilan bog'lanish uziladi
        (`ON DELETE CASCADE`). Lekin bu ularning huquqlarini kamaytiradi,
        shuning uchun ta'sirlangan adminlar soni ogohlantirish sifatida
        yoziladi.

        Raises:
            NotFoundError: Bunday rol yo'q.
            ConflictError: Rol himoyalangan.
        """
        role = await self.get_by_id(session=session, role_id=role_id)

        if role.is_protected:
            logger.warning(
                "Himoyalangan rolni o'chirishga urinish to'sildi: id=%s name=%s "
                "(urinib ko'rgan admin id=%s)",
                role.id,
                role.name,
                current_admin.id,
            )
            raise ConflictError("Protected role cannot be deleted")

        affected = await self.role_repo.count_admins_with_role(
            session=session, role_id=role_id
        )
        name = role.name

        try:
            await self.role_repo.delete(session=session, role=role)
            await session.commit()
        except Exception:
            await session.rollback()
            logger.error("Rolni o'chirishda xato: id=%s", role_id, exc_info=True)
            raise

        if affected:
            logger.warning(
                "Rol o'chirildi va %s ta adminning huquqlari kamaydi: name=%s",
                affected,
                name,
            )

        logger.info(
            "Rol o'chirildi: id=%s name=%s (o'chirgan admin id=%s)",
            role_id,
            name,
            current_admin.id,
        )

    # --- Adminga rol biriktirish ---------------------------------------

    async def assign_to_admin(
        self,
        session: AsyncSession,
        role_id: int,
        admin_id: int,
        current_admin: Admins,
    ) -> Admins:
        """Adminga rol biriktiradi.

        Raises:
            NotFoundError: Rol yoki admin topilmadi.
            ForbiddenError: Himoyalangan rolni SUPERADMIN bo'lmagan admin
                bermoqchi (imtiyoz eskalatsiyasi).
            ConflictError: Bu rol adminda allaqachon bor.
        """
        role = await self.get_by_id(session=session, role_id=role_id)
        admin = await self._get_admin(session=session, admin_id=admin_id)

        self._guard_protected_role(role=role, current_admin=current_admin)

        if await self.role_repo.has_grant(
            session=session, admin_id=admin_id, role_id=role_id
        ):
            raise ConflictError("Admin already has this role")

        try:
            await self.role_repo.assign_role_to_admin(
                session=session, admin_id=admin_id, role_id=role_id
            )
            await session.commit()
            await session.refresh(admin)
        except Exception:
            await session.rollback()
            logger.error(
                "Rol biriktirishda xato: admin_id=%s role_id=%s",
                admin_id,
                role_id,
                exc_info=True,
            )
            raise

        # "Kim bergani" `admin_roles` jadvalida saqlanmaydi (u yerda
        # `admins.id` ga ikkinchi tashqi kalit paydo bo'lib, relationship
        # noaniq bo'lib qolardi), shuning uchun aynan shu log yozuvi
        # keyinchalik tekshirishning yagona manbasi bo'ladi.
        logger.info(
            "Rol biriktirildi: admin_id=%s role=%s (bergan admin id=%s)",
            admin_id,
            role.name,
            current_admin.id,
        )

        return admin

    async def revoke_from_admin(
        self,
        session: AsyncSession,
        role_id: int,
        admin_id: int,
        current_admin: Admins,
    ) -> Admins:
        """Admindan rolni olib tashlaydi.

        Uchta qopqon:

        1. Himoyalangan rolni faqat shu rolga ega admin olib tashlay oladi —
           biriktirishdagi kabi.
        2. Admin himoyalangan rolni o'zidan olib tashlay olmaydi: bu
           "eshikni ichkaridan qulflab, kalitni tashqariga tashlash".
        3. Oxirgi SUPERADMIN olib tashlanmaydi — aks holda tizimni
           boshqaradigan hech kim qolmaydi va faqat baza orqali tiklash
           mumkin bo'ladi.

        Raises:
            NotFoundError: Rol, admin yoki biriktirilgan rol topilmadi.
            ForbiddenError: SUPERADMIN bo'lmagan admin himoyalangan rolga
                tegmoqchi.
            ConflictError: O'zidan olib tashlash yoki oxirgi egasini
                yo'qotish.
        """
        role = await self.get_by_id(session=session, role_id=role_id)
        admin = await self._get_admin(session=session, admin_id=admin_id)

        self._guard_protected_role(role=role, current_admin=current_admin)

        if role.is_protected:
            if admin_id == current_admin.id:
                logger.warning(
                    "Admin himoyalangan rolni o'zidan olib tashlashga urindi: id=%s",
                    admin_id,
                )
                raise ConflictError("Cannot revoke a protected role from yourself")

            if (
                await self.role_repo.count_admins_with_role(
                    session=session, role_id=role_id
                )
                <= 1
            ):
                logger.warning(
                    "Oxirgi %s rolini olib tashlashga urinish to'sildi: admin_id=%s",
                    role.name,
                    admin_id,
                )
                raise ConflictError("Cannot revoke the last holder of a protected role")

        if not await self.role_repo.has_grant(
            session=session, admin_id=admin_id, role_id=role_id
        ):
            raise NotFoundError("Admin does not have this role")

        try:
            await self.role_repo.revoke_role_from_admin(
                session=session, admin_id=admin_id, role_id=role_id
            )
            await session.commit()
            await session.refresh(admin)
        except Exception:
            await session.rollback()
            logger.error(
                "Rolni olib tashlashda xato: admin_id=%s role_id=%s",
                admin_id,
                role_id,
                exc_info=True,
            )
            raise

        logger.info(
            "Rol olib tashlandi: admin_id=%s role=%s (olib tashlagan admin id=%s)",
            admin_id,
            role.name,
            current_admin.id,
        )

        return admin

    # --- Ichki yordamchilar ---------------------------------------------

    async def _get_admin(self, session: AsyncSession, admin_id: int) -> Admins:
        """Adminni topadi, bo'lmasa `NotFoundError`.

        `AdminService` ga murojaat qilinmaydi: servislar bir-birini
        chaqirsa, bog'lanishlar chalkashadi. Repozitoriy esa ikkalasi uchun
        ham umumiy va arzon.
        """
        admin = await self.admin_repo.get_by_id(session=session, admin_id=admin_id)

        if admin is None:
            raise NotFoundError("Admin not found")

        return admin

    def _guard_protected_role(self, role: Roles, current_admin: Admins) -> None:
        """Himoyalangan rolga faqat shu rol egasi tega olishini ta'minlaydi.

        Bu — imtiyoz eskalatsiyasiga qarshi asosiy to'siq. `role:assign`
        ruxsati "rollarni tarqatish" degani, "o'zingga cheksiz huquq berish"
        degani emas.

        Raises:
            ForbiddenError: Joriy adminda himoyalangan rol yo'q.
        """
        if not role.is_protected:
            return

        if admin_has_role(current_admin, SUPERADMIN_ROLE):
            return

        logger.warning(
            "Imtiyoz eskalatsiyasiga urinish to'sildi: admin_id=%s role=%s",
            current_admin.id,
            role.name,
        )
        raise ForbiddenError("Only a SUPERADMIN can manage a protected role")

    async def _resolve_permissions(
        self, session: AsyncSession, codes: list[str]
    ) -> list[Permissions]:
        """Ruxsat kodlarini bazadagi obyektlarga aylantiradi.

        Topilmagan kod jimgina tashlab yuborilmaydi: aks holda admin rolga
        beshta ruxsat bergan deb o'ylab, aslida to'rttasi biriktirilgan
        rolni olardi va buni faqat kimdir 403 olganda sezardi.

        Raises:
            NotFoundError: Kamida bitta kod bazada yo'q.
        """
        # Bir xil kod ikki marta yuborilishi mumkin — bog'lovchi jadvalda
        # takroriy kalit xatosi chiqmasligi uchun ular birlashtiriladi.
        unique_codes = sorted(set(codes))
        permissions = await self.role_repo.get_permissions_by_codes(
            session=session, codes=unique_codes
        )

        if len(permissions) != len(unique_codes):
            found = {permission.code for permission in permissions}
            missing = [code for code in unique_codes if code not in found]
            logger.warning("Bazada mavjud bo'lmagan ruxsat kodlari: %s", missing)
            raise NotFoundError(f"Unknown permissions: {', '.join(missing)}")

        return permissions
