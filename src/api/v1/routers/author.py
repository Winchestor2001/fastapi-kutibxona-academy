"""Mualliflar endpoint'lari.

Kitoblar router'idagi kabi, `GET` so'rovlari Redis'da keshlanadi —
mualliflar ro'yxati kitoblarnikidan ham kam o'zgaradi.
"""

from fastapi import APIRouter, Depends, status
from pydantic import TypeAdapter
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies import get_author_service
from src.core.cache import AUTHORS_PREFIX, build_key, get_or_set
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
    service: AuthorService = Depends(get_author_service)
):
    """Yangi muallif qo'shadi. Shu ismli muallif bo'lsa — 409."""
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
    service: AuthorService = Depends(get_author_service)
):
    """Muallifni qisman yangilaydi. Yuborilmagan maydonlar tegilmaydi."""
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
    service: AuthorService = Depends(get_author_service)
):
    """Muallifni o'chiradi — uning kitoblari ham kaskad bo'yicha o'chadi."""
    await service.delete(session=session, author_id=author_id)
