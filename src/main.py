"""FastAPI ilovasining kirish nuqtasi: router'lar va xato handler'lari.

Xato handler'lari — loglash uchun eng qulay nuqta: qaysi qatlamda xato
ko'tarilganidan qat'i nazar, har bir muvaffaqiyatsiz so'rov shu yerdan
o'tadi. Shuning uchun servislar domen xatolarini o'zi loglamaydi —
takrorlanib ketmasligi uchun.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from starlette import status

from loggers import get_logger
from src.api.v1 import main_routers
from src.config import settings
from src.core.cache import close_redis, ping_redis
from src.core.exceptions import AppError

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Ilova ishga tushishi va to'xtashini boshqaradi.

    `yield` gacha bo'lgan qism server so'rovlarni qabul qilishdan oldin,
    keyingi qismi esa to'xtash paytida bir marta bajariladi. Log faylida
    shu ikki satr orasidagi yozuvlar bitta ishga tushirishga tegishli
    ekani ko'rinib turadi.

    Redis shu yerda bir marta tekshiriladi: agar u ishlamayotgan bo'lsa,
    ilova baribir ishga tushadi — bu haqda ogohlantirish logda qoladi va
    so'rovlar to'g'ridan-to'g'ri bazaga tushaveradi.
    """
    logger.info("Kutubxona API ishga tushdi")

    await ping_redis()

    yield

    await close_redis()

    logger.info("Kutubxona API to'xtatildi")


app = FastAPI(title="Kutubxona API", lifespan=lifespan)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    """Domen xatolarini HTTP javobga o'giradi.

    Servis qatlami `NotFoundError`, `ConflictError` kabi xatolarni ko'taradi;
    shu yerda ularning `status_code` va `detail` maydonlari javobga aylanadi.
    Bu handler bo'lmasa, hammasi 500 bo'lib chiqib ketardi.

    Log darajasi status kodiga qarab tanlanadi: 4xx — mijoz noto'g'ri
    so'rov yuborgan (bu kutilgan holat), 5xx esa bizning kodimizda muammo
    borligini bildiradi va e'tibor talab qiladi.
    """
    log = logger.error if exc.status_code >= 500 else logger.warning
    log(
        "%s %s -> %s: %s",
        request.method,
        request.url.path,
        exc.status_code,
        exc.detail,
    )

    headers = (
        {"WWW-Authenticate": "Bearer"}
        if exc.status_code == status.HTTP_401_UNAUTHORIZED
        else None
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=headers,
    )


@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
    """Baza cheklovlari buzilganda 409 qaytaradi.

    Servislar dublikatni oldindan tekshiradi, lekin parallel so'rovlar
    tekshiruvdan birga o'tib ketishi mumkin — bu zaxira himoya. Xatoning
    matni javobga qo'shilmaydi, aks holda baza tuzilishi oshkor bo'lardi.

    Javobga tushmagan tafsilot logga yoziladi: qaysi cheklov buzilgani
    faqat shu yerdan bilinadi. `exc_info` — to'liq traceback bilan, chunki
    bu holat kod bilan bazadagi qoidalar mos kelmayotganini anglatishi
    mumkin va uni tuzatish uchun aniq joy kerak.
    """
    logger.error(
        "%s %s -> IntegrityError: %s",
        request.method,
        request.url.path,
        exc.orig,
        exc_info=exc,
    )

    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": "Request conflicts with existing data"},
    )


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
    """Kutilmagan `ValueError` uchun zaxira handler — 500 o'rniga 400.

    Bu handler xatoni "yumshatib" yuboradi, shuning uchun traceback bilan
    loglash muhim: aks holda kodda haqiqiy bug bo'lsa ham, u tashqaridan
    oddiy 400 bo'lib ko'rinib, sezilmay qolardi.
    """
    logger.error(
        "%s %s -> ValueError: %s",
        request.method,
        request.url.path,
        exc,
        exc_info=exc,
    )

    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": str(exc)},
    )


app.include_router(main_routers)

# Yuklangan fayllarni tarqatish. `mount` — bu manzil ostidagi hamma
# so'rovlar alohida ilovaga (bu yerda `StaticFiles`) o'tkazilishini
# bildiradi: `/media/books/covers/3f2a.jpg` so'rovi `media/` papkasidan
# o'sha faylni topib beradi va router'largacha yetib bormaydi.
#
# `StaticFiles` papka mavjud bo'lmasa xato beradi, shuning uchun
# `check_dir=False` qo'yilgan: birinchi fayl yuklanganda papka o'zi
# yaratiladi.
#
# Ishlab chiqarishda (production) bu vazifa odatda nginx yoki CDN'ga
# beriladi — statik fayllarni tarqatishda ular Python'dan ancha tez.
app.mount(
    settings.MEDIA_URL_PREFIX,
    StaticFiles(directory=settings.media_root_path, check_dir=False),
    name="media",
)

if __name__ == "__main__":
    # Paket ildizi `src` bo'lgani uchun modul yo'li ham `src.main` bo'lishi shart.
    uvicorn.run("src.main:app", port=8888, reload=True)
