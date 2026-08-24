"""Kitoblar endpoint'lari.

O'qish amallari ochiq, yozuv amallari esa ruxsatga ega admin talab qiladi:
`book:write` qo'shish, tahrirlash, rasm va fayl biriktirish uchun,
`book:delete` — o'chirish uchun.

Diqqat, mijoz uchun buzuvchi o'zgarish: ilgari bu endpoint'lar oddiy a'zo
tokeni (`Authorization: Bearer ...`) bilan ishlardi, ya'ni istalgan
ro'yxatdan o'tgan o'quvchi katalogni tahrirlay olardi. Endi ular admin
Basic Auth (`Authorization: Basic ...`) talab qiladi.

Kitoblar ro'yxati — loyihadagi eng ko'p so'raladigan va eng kam
o'zgaradigan ma'lumot, shuning uchun ikkala `GET` ham Redis'da keshlanadi.
Keshni bo'shatish esa bu yerda emas, servis qatlamida bajariladi — kitob
holati faqat o'sha yerda o'zgaradi.

Muqova rasmi va kitob faylini ikki xil yo'l bilan biriktirish mumkin:
kitob yaratilayotganda birdaniga yoki keyinroq alohida endpoint orqali.
Ikkalasi ham JSON emas, `multipart/form-data` qabul qiladi: bitta so'rovda
ham matn maydonlari, ham faylning ikkilik (binary) tarkibi yuboriladi.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from pydantic import TypeAdapter
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies import get_book_service, require_permission
from src.core.cache import BOOKS_PREFIX, build_key, get_or_set
from src.core.permissions import Permission
from src.database.models import Admins
from src.database.session import get_session
from src.schemas.book import BookDetailSchema, CreateBookschema, UpdateBookschema
from src.services.book_service import BookService


router = APIRouter(
    prefix='/books',
    tags=['Books']
)

# Adapter — pydantic sxemasi ustidagi "tarjimon": ORM obyektini sxemaga,
# sxemani keshga yoziladigan JSON'ga va aksincha o'giradi. Uni yasash
# qimmat, shuning uchun modul yuklanganda bir marta tayyorlanadi va
# har bir so'rovda qayta ishlatiladi.
book_adapter = TypeAdapter(BookDetailSchema)
book_list_adapter = TypeAdapter(list[BookDetailSchema])


@router.post(
    "",
    response_model=BookDetailSchema,
    status_code=status.HTTP_201_CREATED,
)
async def create_book(
    # Fayl bilan birga kelgan so'rovda maydonlar JSON tanasida emas, forma
    # maydonlarida keladi — shuning uchun har biri `Form()` bilan e'lon
    # qilinadi. Cheklovlar `CreateBookschema` dagi bilan bir xil: shunda
    # xato javobi 422 bo'lib, aniq qaysi maydon noto'g'riligini ko'rsatadi.
    title: Annotated[str, Form(min_length=2, max_length=255)],
    author_id: Annotated[int, Form(gt=0)],
    publish_year: Annotated[int | None, Form(ge=1000, le=2100)] = None,
    is_available: Annotated[bool, Form()] = True,
    # `File(default=None)` — fayl ixtiyoriy: kitobni rasmsiz ham qo'shish
    # mumkin, keyinroq alohida endpoint orqali biriktiriladi.
    image: UploadFile | None = File(default=None),
    file: UploadFile | None = File(default=None),
    session: AsyncSession = Depends(get_session),
    service: BookService = Depends(get_book_service),
    # Funksiya tanasida ishlatilmaydi — faqat ruxsatni majburlaydi.
    current_admin: Admins = Depends(require_permission(Permission.BOOK_WRITE)),
):
    """Yangi kitob qo'shadi, xohlasa muqova rasmi va fayli bilan birga.

    So'rov `multipart/form-data` ko'rinishida yuboriladi: matn maydonlari
    va ixtiyoriy `image` / `file` fayllari bitta so'rovda ketadi. Fayllar
    berilmasa, kitob shunchaki ularsiz yaratiladi.

    `author_id` bo'yicha muallif yo'q bo'lsa — 404. Fayl formati yoki hajmi
    mos kelmasa — 400 va bunda kitob **yaratilmaydi**: fayl bazaga
    yozishdan oldin tekshiriladi.
    """
    # Servis qatlami forma haqida hech narsa bilmaydi — unga har doim
    # o'sha bir sxema uzatiladi. Shu tufayli `POST /books` ning tashqi
    # ko'rinishi o'zgarsa ham, servis kodiga tegilmaydi.
    data = CreateBookschema(
        title=title,
        publish_year=publish_year,
        is_available=is_available,
        author_id=author_id,
    )

    return await service.create(
        session=session,
        data=data,
        image=image,
        file=file,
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

    Natija keshlanadi. Kalitga uchala filtr ham qo'shiladi — aks holda
    `?q=alisher` bo'yicha topilgan ro'yxat filtrsiz so'rovga ham
    qaytarilib, foydalanuvchi butun katalog o'rniga bitta kitobni
    ko'rgan bo'lardi.

    Args:
        q: Sarlavha bo'yicha qidiruv (registrga bog'liq emas).
        author_id: Muallif bo'yicha filtr.
        is_available: Ko'rsatilmasa — hammasi; `true`/`false` — mos holatdagilar.
    """
    return await get_or_set(
        key=build_key(BOOKS_PREFIX, "list", q, author_id, is_available),
        adapter=book_list_adapter,
        # `loader` — kesh bo'sh bo'lgandagina chaqiriladi. Shuning uchun u
        # darrov bajariladigan chaqiruv emas, `lambda` ichiga o'ralgan.
        loader=lambda: service.get_all(
            session=session,
            q=q,
            author_id=author_id,
            is_available=is_available,
        ),
    )


@router.get("/{book_id}", response_model=BookDetailSchema)
async def get_book(
    book_id: int,
    session: AsyncSession = Depends(get_session),
    service: BookService = Depends(get_book_service),
):
    """ID bo'yicha kitob. Topilmasa — 404.

    Kitob topilmaganda `loader` `NotFoundError` ko'taradi va keshga hech
    narsa yozilmaydi — "mavjud emas" degan javobni keshlash noto'g'ri
    bo'lardi: kitob keyingi soniyada qo'shilishi mumkin.
    """
    return await get_or_set(
        key=build_key(BOOKS_PREFIX, "detail", book_id),
        adapter=book_adapter,
        loader=lambda: service.get_by_id(session=session, book_id=book_id),
    )


@router.patch("/{book_id}", response_model=BookDetailSchema)
async def update_book(
    book_id: int,
    data: UpdateBookschema,
    session: AsyncSession = Depends(get_session),
    service: BookService = Depends(get_book_service),
    current_admin: Admins = Depends(require_permission(Permission.BOOK_WRITE)),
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
    current_admin: Admins = Depends(require_permission(Permission.BOOK_DELETE)),
):
    """Kitobni o'chiradi. Ijara tarixi bo'lsa — 409.

    `book:delete` ruxsati talab qilinadi — qolgan yozuv amallaridan
    farqli o'laroq.
    """
    await service.delete(session=session, book_id=book_id)


@router.post("/{book_id}/image", response_model=BookDetailSchema)
async def upload_book_image(
    book_id: int,
    # `File(...)` — maydon so'rov tanasidagi fayl ekanini bildiradi.
    # `...` esa uni majburiy qiladi.
    image: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
    service: BookService = Depends(get_book_service),
    current_admin: Admins = Depends(require_permission(Permission.BOOK_WRITE)),
):
    """Kitobga muqova rasmini yuklaydi.

    So'rov `multipart/form-data` ko'rinishida yuboriladi, fayl maydoni
    `image` deb nomlanadi. Ruxsat etilgan formatlar: jpg, jpeg, png, webp.

    Kitobda avvaldan rasm bo'lsa, u yangisiga almashtiriladi va eskisi
    diskdan o'chiriladi — bitta kitobning ikkita muqovasi bo'lmaydi.
    """
    return await service.set_image(
        session=session,
        book_id=book_id,
        upload=image,
    )


@router.delete("/{book_id}/image", response_model=BookDetailSchema)
async def delete_book_image(
    book_id: int,
    session: AsyncSession = Depends(get_session),
    service: BookService = Depends(get_book_service),
    current_admin: Admins = Depends(require_permission(Permission.BOOK_WRITE)),
):
    """Kitobning muqova rasmini o'chiradi.

    Rasm allaqachon yo'q bo'lsa ham javob 200 bo'ladi: so'ralgan natija
    ("kitobda rasm qolmasin") baribir bajarilgan.
    """
    return await service.remove_image(session=session, book_id=book_id)


@router.post("/{book_id}/file", response_model=BookDetailSchema)
async def upload_book_file(
    book_id: int,
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
    service: BookService = Depends(get_book_service),
    current_admin: Admins = Depends(require_permission(Permission.BOOK_WRITE)),
):
    """Kitobning elektron nusxasini yuklaydi.

    Ruxsat etilgan formatlar: pdf, epub, txt, docx. Hajm chegarasi
    `MAX_FILE_SIZE_MB` sozlamasida turadi.
    """
    return await service.set_file(
        session=session,
        book_id=book_id,
        upload=file,
    )


@router.delete("/{book_id}/file", response_model=BookDetailSchema)
async def delete_book_file(
    book_id: int,
    session: AsyncSession = Depends(get_session),
    service: BookService = Depends(get_book_service),
    current_admin: Admins = Depends(require_permission(Permission.BOOK_WRITE)),
):
    """Kitobning elektron nusxasini o'chiradi."""
    return await service.remove_file(session=session, book_id=book_id)
