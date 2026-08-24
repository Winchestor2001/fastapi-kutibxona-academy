"""Rollar va ruxsatlar endpoint'lari — RBAC'ni ish vaqtida boshqarish uchun.

Bu router'da keshlash yo'q. Boshqa `GET` endpoint'lar Redis'da keshlanadi,
lekin ruxsatlar — bundan mustasno: eskirgan kesh bu yerda shunchaki eski
ma'lumot emas, xavfsizlik teshigi. Rol bekor qilingan bo'lsa-yu, kesh hali
eski holatni ko'rsatib tursa, olib tashlangan huquq TTL tugaguncha
ishlayverardi.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies import get_role_service, require_permission
from src.core.permissions import Permission
from src.database.models import Admins
from src.database.session import get_session
from src.schemas.admin import AdminDetailSchema
from src.schemas.role import (
    CreateRoleSchema,
    PermissionSchema,
    RoleDetailSchema,
    UpdateRoleSchema,
)
from src.services.role_service import RoleService

router = APIRouter(
    prefix='/roles',
    tags=['Roles']
)


@router.get("", response_model=list[RoleDetailSchema])
async def get_roles(
    current_admin: Admins = Depends(require_permission(Permission.ROLE_READ)),
    session: AsyncSession = Depends(get_session),
    service: RoleService = Depends(get_role_service),
):
    """Barcha rollar — har biri o'z ruxsatlari bilan."""
    return await service.get_all(session=session)


# Bu endpoint `GET /roles/{role_id}` dan OLDIN turishi shart. Starlette
# yo'llarni yozilish tartibida solishtiradi: agar `{role_id}` oldinroq
# bo'lsa, "permissions" satri unga mos kelib qolib, `int` ga aylantirishda
# 422 chiqardi.
@router.get("/permissions", response_model=list[PermissionSchema])
async def get_permissions(
    current_admin: Admins = Depends(require_permission(Permission.PERMISSION_READ)),
    session: AsyncSession = Depends(get_session),
    service: RoleService = Depends(get_role_service),
):
    """Tizimdagi barcha ruxsat kodlari.

    Rol yaratishdan oldin shu ro'yxatga qaraladi — kodlarni hujjatdan
    ko'chirib yozish shart emas.
    """
    return await service.get_all_permissions(session=session)


@router.get("/{role_id}", response_model=RoleDetailSchema)
async def get_role(
    role_id: int,
    current_admin: Admins = Depends(require_permission(Permission.ROLE_READ)),
    session: AsyncSession = Depends(get_session),
    service: RoleService = Depends(get_role_service),
):
    """ID bo'yicha bitta rol; topilmasa — 404."""
    return await service.get_by_id(session=session, role_id=role_id)


@router.post("", response_model=RoleDetailSchema, status_code=status.HTTP_201_CREATED)
async def create_role(
    data: CreateRoleSchema,
    current_admin: Admins = Depends(require_permission(Permission.ROLE_WRITE)),
    session: AsyncSession = Depends(get_session),
    service: RoleService = Depends(get_role_service),
):
    """Yangi rol yaratadi; nom band bo'lsa — 409.

    Ruxsat kodlaridan biri bazada bo'lmasa — 404 va javobda topilmagan
    kodlar ro'yxati.
    """
    return await service.create(
        session=session,
        data=data,
        current_admin=current_admin,
    )


@router.patch("/{role_id}", response_model=RoleDetailSchema)
async def update_role(
    role_id: int,
    data: UpdateRoleSchema,
    current_admin: Admins = Depends(require_permission(Permission.ROLE_WRITE)),
    session: AsyncSession = Depends(get_session),
    service: RoleService = Depends(get_role_service),
):
    """Rolni yangilaydi.

    `permission_codes` yuborilsa, rolning ruxsatlari **to'liq
    almashtiriladi** — yuborilmagan kodlar rolda qolmaydi.
    """
    return await service.update(
        session=session,
        role_id=role_id,
        data=data,
        current_admin=current_admin,
    )


@router.delete("/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_role(
    role_id: int,
    current_admin: Admins = Depends(require_permission(Permission.ROLE_DELETE)),
    session: AsyncSession = Depends(get_session),
    service: RoleService = Depends(get_role_service),
):
    """Rolni o'chiradi.

    Himoyalangan rolni (`SUPERADMIN`) o'chirishga urinish — 409.
    Rolga ega adminlar o'chirilmaydi, faqat shu roli olib tashlanadi.
    """
    await service.delete(
        session=session,
        role_id=role_id,
        current_admin=current_admin,
    )


@router.post("/{role_id}/admins/{admin_id}", response_model=AdminDetailSchema)
async def assign_role(
    role_id: int,
    admin_id: int,
    current_admin: Admins = Depends(require_permission(Permission.ROLE_ASSIGN)),
    session: AsyncSession = Depends(get_session),
    service: RoleService = Depends(get_role_service),
):
    """Adminga rol biriktiradi va uning yangilangan profilini qaytaradi.

    Himoyalangan rolni faqat o'zi shu rolga ega admin bera oladi — aks
    holda 403 (imtiyoz eskalatsiyasi). Rol allaqachon biriktirilgan
    bo'lsa — 409.
    """
    return await service.assign_to_admin(
        session=session,
        role_id=role_id,
        admin_id=admin_id,
        current_admin=current_admin,
    )


@router.delete("/{role_id}/admins/{admin_id}", response_model=AdminDetailSchema)
async def revoke_role(
    role_id: int,
    admin_id: int,
    current_admin: Admins = Depends(require_permission(Permission.ROLE_ASSIGN)),
    session: AsyncSession = Depends(get_session),
    service: RoleService = Depends(get_role_service),
):
    """Admindan rolni olib tashlaydi.

    204 emas, adminning yangilangan profili qaytariladi — natijada qaysi
    rollar qolganini ko'rish uchun qo'shimcha so'rov kerak bo'lmaydi.

    Himoyalangan rolni o'zidan olib tashlash yoki uning oxirgi egasini
    yo'qotish — 409.
    """
    return await service.revoke_from_admin(
        session=session,
        role_id=role_id,
        admin_id=admin_id,
        current_admin=current_admin,
    )
