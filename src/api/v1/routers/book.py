"""Kitoblar endpoint'lari.

O'qish amallari ochiq, yozuv amallari esa token talab qiladi.
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies import get_book_service, get_current_member
from src.database.models import Members
from src.database.session import get_session
from src.schemas.book import BookDetailSchema, CreateBookschema, UpdateBookschema
from src.services.book_service import BookService


router = APIRouter(
    prefix='/books',
    tags=['Books']
)


@router.post(
    "",
    response_model=BookDetailSchema,
    status_code=status.HTTP_201_CREATED,
)
async def create_book(
    data: CreateBookschema,
    session: AsyncSession = Depends(get_session),
    service: BookService = Depends(get_book_service),
    # Funksiya tanasida ishlatilmaydi — faqat autentifikatsiyani majburlaydi.
    current_member: Members = Depends(get_current_member),
):
    """Yangi kitob qo'shadi. `author_id` bo'yicha muallif yo'q bo'lsa — 404."""
    return await service.create(
        session=session,
        data=data
    )


@router.get("", response_model=list[BookDetailSchema])
async def get_all_books(
    q: str | None = Query(default=None, min_length=1, max_length=255),
    author_id: int | None = Query(default=None, gt=0),
    is_available: bool | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
    service: BookService = Depends(get_book_service),
):
    """Kitoblar ro'yxati.

    Args:
        q: Sarlavha bo'yicha qidiruv (registrga bog'liq emas).
        author_id: Muallif bo'yicha filtr.
        is_available: Ko'rsatilmasa — hammasi; `true`/`false` — mos holatdagilar.
    """
    return await service.get_all(
        session=session,
        q=q,
        author_id=author_id,
        is_available=is_available
    )


@router.get("/{book_id}", response_model=BookDetailSchema)
async def get_book(
    book_id: int,
    session: AsyncSession = Depends(get_session),
    service: BookService = Depends(get_book_service),
):
    """ID bo'yicha kitob. Topilmasa — 404."""
    return await service.get_by_id(session=session, book_id=book_id)


@router.patch("/{book_id}", response_model=BookDetailSchema)
async def update_book(
    book_id: int,
    data: UpdateBookschema,
    session: AsyncSession = Depends(get_session),
    service: BookService = Depends(get_book_service),
    current_member: Members = Depends(get_current_member),
):
    """Kitobni qisman yangilaydi.

    `is_available` bu yerdan o'zgartirilmaydi — u faqat ijara amallari
    orqali boshqariladi.
    """
    return await service.update(
        session=session,
        book_id=book_id,
        data=data
    )


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_book(
    book_id: int,
    session: AsyncSession = Depends(get_session),
    service: BookService = Depends(get_book_service),
    current_member: Members = Depends(get_current_member),
):
    """Kitobni o'chiradi. Ijara tarixi bo'lsa — 409."""
    await service.delete(session=session, book_id=book_id)
