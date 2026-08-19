"""Ilova sozlamalari — muhit o'zgaruvchilari (.env) dan o'qiladi."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """`.env` faylidagi qiymatlarni tipizatsiya qilib yuklaydi.

    Default qiymati ko'rsatilmagan maydonlar majburiy — ular `.env` da
    bo'lmasa, ilova ishga tushishida `ValidationError` bilan to'xtaydi.
    """

    DB_HOST: str
    DB_PORT: int
    DB_NAME: str
    DB_USER: str
    DB_PASS: str

    # Bajarilgan SQL'ni logga chiqarish. Prod'da o'chiq bo'lishi shart —
    # aks holda INSERT qiymatlari (email, parol hash'i) logga tushadi.
    DB_ECHO: bool = False

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str
    JWT_ACCESS_TOKEN_EXPIRED_MINUTE: int
    JWT_REFRESH_TOKEN_EXPIRED_MINUTE: int

    model_config = SettingsConfigDict(env_file=".env")

    @property
    def postgresql_dsn(self) -> str:
        """SQLAlchemy uchun asyncpg drayveri bilan ulanish satri."""
        return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASS}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"


# Butun ilova bo'ylab ishlatiladigan yagona nusxa.
settings = Settings()  # type: ignore
