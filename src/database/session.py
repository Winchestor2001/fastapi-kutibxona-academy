"""Baza ulanishi: engine, sessiya fabrikasi va so'rov bo'yicha sessiya."""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from src.config import settings
from collections.abc import AsyncGenerator


engain = create_async_engine(
    settings.postgresql_dsn, echo=settings.DB_ECHO
    )


# `expire_on_commit=False` — commit'dan keyin ham obyekt maydonlariga
# qo'shimcha SQL so'rovsiz murojaat qilish uchun (response'ni yig'ishda kerak).
session_factory = async_sessionmaker(
    bind=engain,
    class_=AsyncSession,
    expire_on_commit=False
)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Har bir so'rov uchun sessiya beradigan FastAPI dependency'si.

    Xato yuz bersa tranzaksiyani orqaga qaytaradi va xatoni yuqoriga uzatadi;
    sessiyaning o'zi `async with` blokidan chiqishda yopiladi.
    """
    async with session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
