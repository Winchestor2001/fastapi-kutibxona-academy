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


def mask_email(email: str) -> str:
    """Email'ni logga yozish uchun qisman yashiradi: `bexruz@mail.uz` → `be***@mail.uz`.

    Muvaffaqiyatsiz kirish urinishlarini logga yozish kerak — usiz parol
    tanlash hujumini payqab bo'lmaydi. Lekin email to'liq holda log fayliga
    tushsa, fayl bir kun begona qo'lga o'tganda tayyor manzillar ro'yxatiga
    aylanadi. Domen qoladi (hujum qaysi tashkilotga qaratilganini ko'rish
    uchun), lokal qismidan esa faqat birinchi ikki belgi.

    Args:
        email: Ochiq email manzili.

    Returns:
        Logga yozishga yaroqli, qisman yashirilgan satr.
    """
    local, separator, domain = email.partition("@")

    # `@` yo'q bo'lsa bu email emas (validatsiyadan o'tmagan qiymat) —
    # baribir to'liq yozmaymiz, chunki u nima ekani noma'lum.
    if not separator:
        return f"{local[:2]}***"

    return f"{local[:2]}***@{domain}"
