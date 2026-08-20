"""Ilova sozlamalari — muhit o'zgaruvchilari (.env) dan o'qiladi."""

from pathlib import Path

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

    # --- Redis va kesh ---
    # Bularning hammasida default qiymat bor: kesh — ilovaning ishlashi uchun
    # shart bo'lmagan qo'shimcha qatlam, shuning uchun `.env` da hech narsa
    # yozilmasa ham loyiha standart sozlama bilan ishga tushaveradi.
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str | None = None

    # Keshni butunlay o'chirish kaliti. Test yozayotganda yoki keshga
    # bog'liq muammoni tekshirayotganda qulay: kodga tegmasdan
    # `CACHE_ENABLED=False` qo'yiladi va barcha so'rovlar to'g'ridan-to'g'ri
    # bazaga tushadi.
    CACHE_ENABLED: bool = True

    # Kesh yozuvi necha soniya yashaydi. Bu — "ma'lumot qancha vaqt
    # eskirgan bo'lishi mumkin" degan savolga javob. Kutubxona ro'yxati
    # sekundiga o'zgarmaydi, shuning uchun 60 soniya xavfsiz boshlang'ich
    # qiymat.
    CACHE_TTL_SECONDS: int = 60

    # --- Yuklanadigan fayllar ---
    # Fayllar loyiha ichidagi papkada saqlanadi (S3 va shunga o'xshash
    # tashqi xizmatlar ishlatilmaydi). Yo'l nisbiy bo'lsa, u loyiha
    # ildizidan hisoblanadi.
    MEDIA_ROOT: str = "media"

    # Fayllar shu prefiks orqali tarqatiladi: `/media/books/covers/<nom>.jpg`.
    MEDIA_URL_PREFIX: str = "/media"

    # Hajm chegaralari. Ular ikki sababga ko'ra kerak: disk cheksiz emas va
    # chegarasiz yuklash — xizmatni ishdan chiqarishning eng oson yo'li.
    MAX_IMAGE_SIZE_MB: int = 5
    MAX_FILE_SIZE_MB: int = 25

    model_config = SettingsConfigDict(env_file=".env")

    @property
    def redis_dsn(self) -> str:
        """`redis://[:parol@]host:port/db` ko'rinishidagi ulanish satri."""
        auth = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{auth}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    @property
    def media_root_path(self) -> Path:
        """`MEDIA_ROOT` ning mutlaq yo'li.

        Nisbiy yo'l joriy ish papkasiga emas, loyiha ildiziga nisbatan
        hisoblanadi — aks holda serverni boshqa papkadan ishga tushirganda
        fayllar butunlay boshqa joyga tushib qolardi.
        """
        media_root = Path(self.MEDIA_ROOT)

        if media_root.is_absolute():
            return media_root

        # `config.py` -> `src/` -> loyiha ildizi
        return Path(__file__).resolve().parent.parent / media_root

    @property
    def postgresql_dsn(self) -> str:
        """SQLAlchemy uchun asyncpg drayveri bilan ulanish satri."""
        return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASS}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"


# Butun ilova bo'ylab ishlatiladigan yagona nusxa.
settings = Settings()  # type: ignore
