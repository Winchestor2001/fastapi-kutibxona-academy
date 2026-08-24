"""Adminlar endpoint'lari — HTTP Basic Auth bilan himoyalangan.

Bu yerda `/login` yoki `/refresh` yo'q: Basic Auth'da alohida "kirish"
qadami bo'lmaydi, login va parol har bir so'rov bilan birga keladi.

Autentifikatsiyadan tashqari bu yerda avtorizatsiya ham bor: adminlar
ustidagi amallar `admin:manage` ruxsatini talab qiladi. Boshqa adminni
yarata olish — amalda "o'zingga yangi kalit yasab olish" degani, shuning
uchun bu ruxsat boshlang'ich rollardan faqat `SUPERADMIN` da bor.

Yagona istisno — `GET /admins/me`: u shaxsni tasdiqlaydi, boshqarmaydi.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies import (
    get_admin_service,
    get_current_admin,
    require_permission,
)
from src.core.permissions import Permission
from src.database.models import Admins
from src.database.session import get_session
from src.schemas.admin import (
    AdminDetailSchema,
    CreateAdminSchema,
    UpdateAdminSchema,
)
from src.services.admin_service import AdminService

router = APIRouter(
    prefix='/admins',
    tags=['Admins']
)


@router.get("/me", response_model=AdminDetailSchema)
async def get_admin_profile(
    current_admin: Admins = Depends(get_current_admin),
):
    """Joriy adminning profili — Basic Auth ishlayotganini tekshirish uchun.

    `response_model` majburiy: usiz ORM obyekti to'g'ridan-to'g'ri
    serializatsiya qilinib, parol hash'i javobga tushib ketardi.

    Bu yagona admin endpoint'i `require_permission()` siz qoladi: u
    boshqaruv amali emas, shaxsni tasdiqlash. Hech qanday roli yo'q admin
    ham o'z profilini ko'ra olishi kerak — aks holda "nega hamma joyda 403
    olyapman" degan savolga javob topishning yo'li yopilardi. Javobdagi
    `roles` maydoni aynan shuni ko'rsatadi.
    """
    return current_admin


@router.get("", response_model=list[AdminDetailSchema])
async def get_admins(
    current_admin: Admins = Depends(require_permission(Permission.ADMIN_MANAGE)),
    session: AsyncSession = Depends(get_session),
    service: AdminService = Depends(get_admin_service),
):
    """Barcha adminlar ro'yxati."""
    return await service.get_all(session=session)


@router.get("/{admin_id}", response_model=AdminDetailSchema)
async def get_admin(
    admin_id: int,
    current_admin: Admins = Depends(require_permission(Permission.ADMIN_MANAGE)),
    session: AsyncSession = Depends(get_session),
    service: AdminService = Depends(get_admin_service),
):
    """ID bo'yicha bitta admin; topilmasa — 404."""
    return await service.get_by_id(session=session, admin_id=admin_id)


@router.post(
    "",
    response_model=AdminDetailSchema,
    status_code=status.HTTP_201_CREATED,
)
async def create_admin(
    data: CreateAdminSchema,
    current_admin: Admins = Depends(require_permission(Permission.ADMIN_MANAGE)),
    session: AsyncSession = Depends(get_session),
    service: AdminService = Depends(get_admin_service),
):
    """Yangi admin qo'shadi; login band bo'lsa — 409.

    Bu endpoint ochiq emas: yangi adminni faqat mavjud admin yarata oladi.
    Eng birinchi admin esa API orqali emas, `scripts/create_admin.py`
    skripti orqali yaratiladi — sabab hujjatda (`docs/autentifikatsiya-darsi.md`) tushuntirilgan.
    """
    return await service.create(session=session, data=data)


@router.patch("/{admin_id}", response_model=AdminDetailSchema)
async def update_admin(
    admin_id: int,
    data: UpdateAdminSchema,
    current_admin: Admins = Depends(require_permission(Permission.ADMIN_MANAGE)),
    session: AsyncSession = Depends(get_session),
    service: AdminService = Depends(get_admin_service),
):
    """Adminni qisman yangilaydi (F.I.Sh., parol, faollik holati)."""
    return await service.update(session=session, admin_id=admin_id, data=data)


@router.delete("/{admin_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_admin(
    admin_id: int,
    current_admin: Admins = Depends(require_permission(Permission.ADMIN_MANAGE)),
    session: AsyncSession = Depends(get_session),
    service: AdminService = Depends(get_admin_service),
):
    """Adminni o'chiradi.

    O'zini yoki oxirgi qolgan adminni o'chirishga urinish — 409.
    """
    await service.delete(
        session=session,
        admin_id=admin_id,
        current_admin_id=current_admin.id,
    )
