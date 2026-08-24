"""Mualliflar endpoint'lari.

Kitoblar router'idagi kabi, `GET` so'rovlari Redis'da keshlanadi —
mualliflar ro'yxati kitoblarnikidan ham kam o'zgaradi.

O'qish hamma uchun ochiq, yozish esa ruxsat talab qiladi: `author:write`
qo'shish va tahrirlash uchun, `author:delete` — o'chirish uchun. Ular
ataylab ikkita alohida ruxsat: noto'g'ri qo'shilgan muallifni tuzatish
oson, o'chirilgan muallifni esa qaytarib bo'lmaydi — u bilan birga uning
barcha kitoblari ham kaskad bo'yicha ketadi.
"""

from fastapi import APIRouter, Depends, status
from pydantic import TypeAdapter
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies import get_author_service, require_permission
from src.core.cache import AUTHORS_PREFIX, build_key, get_or_set
from src.core.permissions import Permission
from src.database.models import Admins
from src.database.session import get_session

from src.schemas.author import CreateAuthorSchema, AuthorDetailSchema, UpdateAuthorSchema
from src.services.author_service import AuthorService


router = APIRouter(
    prefix='/authors',
    tags=['Authors']
)

# Sxema ustidagi adapterlar bir marta yasaladi — tafsilotlar
# `src/api/v1/routers/book.py` da.
author_adapter = TypeAdapter(AuthorDetailSchema)
author_list_adapter = TypeAdapter(list[AuthorDetailSchema])


@router.post("", response_model=AuthorDetailSchema, status_code=status.HTTP_201_CREATED)
async def create_author(
    data: CreateAuthorSchema,
    session: AsyncSession = Depends(get_session),
    service: AuthorService = Depends(get_author_service),
    # Funksiya tanasida ishlatilmaydi — faqat ruxsatni majburlaydi.
    current_admin: Admins = Depends(require_permission(Permission.AUTHOR_WRITE)),
):
    """Yangi muallif qo'shadi. Shu ismli muallif bo'lsa — 409.

    `author:write` ruxsatiga ega admin (Basic Auth) talab qilinadi.
    """
    return await service.create(
        session=session,
        data=data
    )


@router.get("", response_model=list[AuthorDetailSchema])
async def get_all_authors(
    session: AsyncSession = Depends(get_session),
    service: AuthorService = Depends(get_author_service)
):
    """Barcha mualliflar ro'yxati (yangisidan eskisiga).

    Bu endpoint'da filtr yo'q, shuning uchun kalit ham bitta: `authors:list`.
    """
    return await get_or_set(
        key=build_key(AUTHORS_PREFIX, "list"),
        adapter=author_list_adapter,
        loader=lambda: service.get_all(session=session),
    )


@router.patch("/{author_id}", response_model=AuthorDetailSchema)
async def update_author(
    author_id: int,
    data: UpdateAuthorSchema,
    session: AsyncSession = Depends(get_session),
    service: AuthorService = Depends(get_author_service),
    current_admin: Admins = Depends(require_permission(Permission.AUTHOR_WRITE)),
):
    """Muallifni qisman yangilaydi. Yuborilmagan maydonlar tegilmaydi.

    `author:write` ruxsatiga ega admin (Basic Auth) talab qilinadi.
    """
    return await service.update(
        session=session,
        author_id=author_id,
        data=data
    )


@router.get("/{author_id}", response_model=AuthorDetailSchema)
async def get_author(
    author_id: int,
    session: AsyncSession = Depends(get_session),
    service: AuthorService = Depends(get_author_service)
):
    """ID bo'yicha muallif. Topilmasa — 404."""
    return await get_or_set(
        key=build_key(AUTHORS_PREFIX, "detail", author_id),
        adapter=author_adapter,
        loader=lambda: service.get_by_id(session=session, author_id=author_id),
    )


@router.delete("/{author_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_author(
    author_id: int,
    session: AsyncSession = Depends(get_session),
    service: AuthorService = Depends(get_author_service),
    current_admin: Admins = Depends(require_permission(Permission.AUTHOR_DELETE)),
):
    """Muallifni o'chiradi — uning kitoblari ham kaskad bo'yicha o'chadi.

    `author:delete` ruxsatiga ega admin (Basic Auth) talab qilinadi.
    """
    await service.delete(session=session, author_id=author_id)
