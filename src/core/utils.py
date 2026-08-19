"""Umumiy yordamchi funksiyalar."""

from datetime import UTC, datetime


def utc_now() -> datetime:
    """Naive (timezone'siz) UTC vaqtni qaytaradi.

    Bazadagi barcha vaqt ustunlari `TIMEZONE('utc', now())` default'i bilan
    `TIMESTAMP WITHOUT TIME ZONE` tipida saqlanadi. asyncpg bunday ustunga
    timezone'li datetime yozishga ruxsat bermaydi, shuning uchun `tzinfo`
    olib tashlanadi.
    """
    return datetime.now(UTC).replace(tzinfo=None)
