"""FastAPI ilovasining kirish nuqtasi: router'lar va xato handler'lari."""

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette import status

from src.api.v1 import main_routers
from src.core.exceptions import AppError

app = FastAPI(title="Kutubxona API")


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    """Domen xatolarini HTTP javobga o'giradi.

    Servis qatlami `NotFoundError`, `ConflictError` kabi xatolarni ko'taradi;
    shu yerda ularning `status_code` va `detail` maydonlari javobga aylanadi.
    Bu handler bo'lmasa, hammasi 500 bo'lib chiqib ketardi.
    """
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
    """
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": "Request conflicts with existing data"},
    )


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
    """Kutilmagan `ValueError` uchun zaxira handler — 500 o'rniga 400."""
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": str(exc)},
    )


app.include_router(main_routers)

if __name__ == "__main__":
    # Paket ildizi `src` bo'lgani uchun modul yo'li ham `src.main` bo'lishi shart.
    uvicorn.run("src.main:app", port=8888, reload=True)
