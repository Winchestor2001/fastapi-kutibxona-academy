from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from src.config import settings
from collections.abc import AsyncGenerator


engain = create_async_engine(
    settings.postgresql_dsn, echo=settings.DB_ECHO
    )


session_factory = async_sessionmaker(
    bind=engain,
    class_=AsyncSession,
    expire_on_commit=False
)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with session_factory() as session:
        try:
            yield session
        except:
            await session.rollback()
            raise


