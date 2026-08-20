"""Ilova bo'ylab yagona logging sozlamasi.

Har bir modul o'z logger'ini `get_logger(__name__)` orqali oladi — shunda
xabar qaysi fayldan chiqqani log satrida ko'rinib turadi va darajalarni
modul bo'yicha alohida boshqarish mumkin bo'ladi.

Ikkita chiqish kanali bor va ularning darajasi ataylab har xil:

* **konsol** — `LOG_LEVEL` (default `INFO`): ishlab chiqish paytida
  so'rovlar oqimini kuzatish uchun;
* **fayl** (`logs/debug.log`) — `LOG_FILE_LEVEL` (default `WARNING`): faqat
  e'tibor talab qiladigan hodisalar saqlanadi, aks holda fayl oddiy
  muvaffaqiyatli so'rovlar bilan to'lib ketardi.

Darajalar muhit o'zgaruvchilari orqali o'zgartiriladi, masalan barcha
biznes hodisalari faylga ham tushsin desangiz:

    LOG_FILE_LEVEL=INFO python -m src.main

Loyihada darajalar quyidagicha taqsimlangan:

* `debug`   — diagnostika uchun tafsilotlar (har so'rovdagi Basic Auth va h.k.);
* `info`    — muvaffaqiyatli holat o'zgarishi (yaratildi, yangilandi, kirdi);
* `warning` — qoida bo'yicha rad etilgan urinish (409, 401, 403);
* `error`   — kutilmagan xato, kodda yoki bazada muammo bor.

Logga hech qachon parol, parol hash'i yoki token yozilmaydi — log fayli
odatda kodning o'zidan ko'ra kengroq doiraga ochiq bo'ladi.
"""

import logging
import os
from logging import FileHandler, Logger, StreamHandler
from typing import Any

LOG_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "logs"))
LOG_FILE = os.path.join(LOG_DIR, "debug.log")

# `exist_ok=True` — parallel ishga tushgan ikkita jarayon papkani bir vaqtda
# yaratmoqchi bo'lganda ham xato bo'lmasligi uchun.
os.makedirs(LOG_DIR, exist_ok=True)

logging_format = "%(asctime)s [%(levelname)s]|[%(process)d]| %(name)s: %(message)s"
time_logging_format = "%Y-%m-%d %H:%M:%S"


def _resolve_level(env_name: str, default: int) -> int:
    """Muhit o'zgaruvchisidagi daraja nomini `logging` konstantasiga o'giradi.

    Noto'g'ri qiymat yozilgan bo'lsa ilova to'xtamaydi — default daraja
    ishlatiladi, chunki logging sozlamasidagi xato tufayli butun servis
    ishga tushmay qolishi mantiqsiz.

    Args:
        env_name: O'zgaruvchi nomi, masalan `LOG_LEVEL`.
        default: Qiymat bo'lmasa yoki noto'g'ri bo'lsa ishlatiladigan daraja.
    """
    # `getLevelName("INFO")` sonni qaytaradi, tanilmagan nom uchun esa
    # "Level FOO" satrini — shuning uchun natija turini tekshiramiz.
    level = logging.getLevelName(os.getenv(env_name, "").strip().upper())
    return level if isinstance(level, int) else default


log_level = _resolve_level("LOG_LEVEL", logging.INFO)
file_log_level = _resolve_level("LOG_FILE_LEVEL", logging.WARNING)


def get_file_handler() -> FileHandler:
    """Loglarni `logs/debug.log` fayliga qo'shib boruvchi handler."""
    file_handler = logging.FileHandler(LOG_FILE, "a", "utf-8")
    file_handler.setLevel(file_log_level)
    file_handler.setFormatter(logging.Formatter(logging_format, time_logging_format))
    return file_handler


def get_stream_handler() -> StreamHandler:  # type: ignore
    """Loglarni konsolga chiqaruvchi handler."""
    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(log_level)
    stream_handler.setFormatter(logging.Formatter(logging_format, time_logging_format))
    return stream_handler


def get_logger(name: Any, *, plain_format: bool = False) -> Logger:
    """Nomlangan logger qaytaradi (bir marta sozlanadi, keyin keshdan olinadi).

    Args:
        name: Odatda `__name__` — modul yo'li log satrida ko'rinadi.
        plain_format: `True` bo'lsa faqat konsolga, daraja va modul nomisiz
            soddalashtirilgan ko'rinishda yozadi (CLI chiqishi uchun).

    Returns:
        Handler'lari sozlangan `Logger`.
    """
    logger = logging.getLogger(name)

    # `getLogger` bir xil nom uchun har doim bitta obyektni qaytaradi, ya'ni
    # bu funksiya ikkinchi marta chaqirilsa handler'lar takrorlanib, har bir
    # xabar ikki marta yozilib qolardi.
    if logger.handlers:
        return logger

    # Logger'ning o'z darajasi handler'lardan qat'iy past bo'lishi shart:
    # u filtrni birinchi bo'lib qo'llaydi, shuning uchun bu yerda kesilgan
    # xabar handler'gacha umuman yetib bormaydi.
    logger.setLevel(min(log_level, file_log_level))

    if plain_format:
        formatter = logging.Formatter(
            "%(asctime)s [%(process)d]| %(message)s", time_logging_format
        )
        stream_handler = StreamHandler()
        stream_handler.setLevel(log_level)
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)
    else:
        logger.addHandler(get_file_handler())
        logger.addHandler(get_stream_handler())

    # Root logger'ga uzatilmaydi — aks holda uvicorn o'z handler'i bilan
    # xuddi shu xabarni yana bir marta chiqarardi.
    logger.propagate = False
    return logger
