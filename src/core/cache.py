"""Redis'dagi kesh bilan ishlash.

Kesh nima uchun kerak?
    `GET /books` kabi so'rovlar juda tez-tez keladi, javobi esa deyarli
    o'zgarmaydi. Har safar bazaga borish o'rniga natijani Redis'da (xotirada)
    saqlab, keyingi so'rovlarga tayyor javobni beramiz. Bu bazadagi yukni
    ham, javob vaqtini ham keskin kamaytiradi.

Bu moduldagi ikkita asosiy funksiya keshning ikki tomonini bajaradi:

* `get_or_set()` — o'qishda: keshda bor bo'lsa o'shani, yo'q bo'lsa bazadan
  olib, keshga yozib qaytaradi;
* `invalidate()` — yozishda: ma'lumot o'zgargach eskirgan kesh yozuvlarini
  o'chiradi.

Asosiy qoida: **kesh ishlamay qolsa, ilova ishlashda davom etadi.** Redis
o'chib qolgani — bu javob sekinlashishi, lekin API to'xtashi emas. Shuning
uchun bu yerdagi barcha Redis chaqiruvlari `RedisError` uchun himoyalangan:
xato logga yoziladi va kod bazadan o'qishga o'tib ketadi.
"""

from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from pydantic import TypeAdapter
from redis.asyncio import Redis
from redis.exceptions import RedisError

from loggers import get_logger
from src.config import settings

logger = get_logger(__name__)

T = TypeVar("T")

# Kalitlarning yuqori darajadagi bo'limlari. Ular bo'yicha keshni guruh-guruh
# o'chirish qulay: `books:` prefiksi bilan boshlangan hamma narsa — kitoblar
# haqidagi kesh.
BOOKS_PREFIX = "books"
AUTHORS_PREFIX = "authors"

# Ulanish bir marta yaratilib, butun ilova bo'ylab qayta ishlatiladi.
# `redis-py` ichida ulanishlar puli bor, shuning uchun bu obyekt
# ko'p so'rovlar tomonidan bir vaqtda ishlatilishi xavfsiz.
_redis: Redis | None = None


def get_redis() -> Redis:
    """Umumiy Redis ulanishini qaytaradi (birinchi chaqiruvda yaratadi).

    `decode_responses=True` — Redis qiymatlarni bayt sifatida saqlaydi, bu
    parametr esa ularni avtomatik `str` ga o'giradi. Biz JSON saqlaymiz,
    shuning uchun har safar qo'lda `.decode()` qilib o'tirmaymiz.
    """
    global _redis

    if _redis is None:
        _redis = Redis.from_url(settings.redis_dsn, decode_responses=True)

    return _redis


async def ping_redis() -> bool:
    """Redis javob berayotganini tekshiradi (ilova ishga tushganda chaqiriladi).

    Returns:
        Ulanish muvaffaqiyatli bo'lsa `True`, aks holda `False`.
    """
    if not settings.CACHE_ENABLED:
        logger.info("Kesh o'chirilgan (CACHE_ENABLED=False)")
        return False

    try:
        await get_redis().ping()
    except RedisError as exc:
        # Bu — xato emas, ogohlantirish: ilova keshsiz ham ishlaydi.
        logger.warning("Redis'ga ulanib bo'lmadi, kesh ishlamaydi: %s", exc)
        return False

    logger.info("Redis'ga ulanildi: %s", settings.redis_dsn)
    return True


async def close_redis() -> None:
    """Ulanishni yopadi — ilova to'xtaganda chaqiriladi."""
    global _redis

    if _redis is not None:
        await _redis.aclose()
        _redis = None
        logger.info("Redis ulanishi yopildi")


def build_key(prefix: str, *parts: Any) -> str:
    """Kesh kalitini yasaydi: `books:detail:12`.

    Kalitlar `:` bilan bo'linadi — bu Redis'dagi umumiy kelishuv va u
    kalitlarni "papka" kabi guruhlash imkonini beradi.

    `None` qiymatlar `-` bilan almashtiriladi, aks holda `q=None` va
    `q=` bir xil kalit berib, filtrsiz so'rov natijasi filtrli so'rovnikiga
    aralashib ketardi.

    Args:
        prefix: Yuqori darajadagi bo'lim, masalan `books`.
        *parts: Kalitning qolgan qismlari.

    Returns:
        To'liq kesh kaliti.
    """
    tail = ":".join("-" if part is None else str(part) for part in parts)
    return f"{prefix}:{tail}" if tail else prefix


async def get_or_set(
    key: str,
    adapter: TypeAdapter[T],
    loader: Callable[[], Awaitable[Any]],
    ttl: int | None = None,
) -> T:
    """Keshdan o'qiydi, bo'lmasa `loader()` ni chaqirib, natijani keshga yozadi.

    Bu naqsh **cache-aside** (yoki *lazy loading*) deb ataladi: kesh o'zi
    hech narsa qilmaydi, uni to'ldirish va bo'shatish ilovaning zimmasida.

    Args:
        key: Kesh kaliti (`build_key()` bilan yasaladi).
        adapter: Javob turini tavsiflovchi pydantic adapteri. U ikki ishni
            bajaradi: ORM obyektini JSON'ga o'girish va keshdagi JSON'ni
            qaytadan sxemaga aylantirish.
        loader: Kesh bo'sh bo'lganda chaqiriladigan funksiya — odatda
            servis metodi.
        ttl: Yashash muddati (soniya). Ko'rsatilmasa `CACHE_TTL_SECONDS`.

    Returns:
        Kesh yoki bazadan olingan, sxemaga aylantirilgan natija.
    """
    if not settings.CACHE_ENABLED:
        return adapter.validate_python(await loader(), from_attributes=True)

    redis = get_redis()

    try:
        cached = await redis.get(key)
    except RedisError as exc:
        # Kesh o'qilmadi — bu javobning sekinlashishi, xato emas.
        logger.warning("Keshdan o'qib bo'lmadi (%s): %s", key, exc)
        cached = None

    if cached is not None:
        try:
            value = adapter.validate_json(cached)
        except ValueError as exc:
            # Keshda eski tuzilishdagi ma'lumot qolib ketgan bo'lishi mumkin
            # (masalan, sxemaga yangi maydon qo'shilgan). Bunday yozuvni
            # o'chirib, bazadan qaytadan o'qiymiz.
            logger.warning("Keshdagi yozuv sxemaga mos emas (%s): %s", key, exc)
            await delete(key)
        else:
            logger.debug("Kesh topildi: %s", key)
            return value

    logger.debug("Keshda yo'q, bazadan o'qiladi: %s", key)

    # `from_attributes=True` — pydantic ORM obyektining maydonlarini o'qiy
    # olishi uchun; usiz u faqat dict va sxema qabul qiladi.
    value = adapter.validate_python(await loader(), from_attributes=True)

    try:
        await redis.set(
            key,
            adapter.dump_json(value),
            ex=ttl or settings.CACHE_TTL_SECONDS,
        )
    except RedisError as exc:
        logger.warning("Keshga yozib bo'lmadi (%s): %s", key, exc)

    return value


async def delete(key: str) -> None:
    """Bitta kesh yozuvini o'chiradi."""
    try:
        await get_redis().delete(key)
    except RedisError as exc:
        logger.warning("Kesh yozuvini o'chirib bo'lmadi (%s): %s", key, exc)


async def invalidate(prefix: str) -> None:
    """Berilgan prefiksdagi barcha kesh yozuvlarini o'chiradi.

    Masalan, kitob yangilangach `invalidate("books")` chaqiriladi va
    `books:list:...`, `books:detail:12` — hammasi o'chadi. Qaysi ro'yxat
    aynan shu kitobni o'z ichiga olganini hisoblab o'tirish murakkab,
    shuning uchun butun bo'lim tozalanadi.

    Bu yerda `KEYS` emas, `SCAN` ishlatiladi. `KEYS` butun bazani bir
    urinishda ko'rib chiqadi va shu vaqt davomida Redis boshqa hech kimga
    javob bermaydi — million kalit bo'lganda bu sezilarli to'xtash degani.
    `SCAN` esa bazani kichik bo'laklarga bo'lib aylanadi.

    Args:
        prefix: Bo'lim nomi, masalan `books`.
    """
    if not settings.CACHE_ENABLED:
        return

    redis = get_redis()
    removed = 0

    try:
        # `scan_iter` — `SCAN` ustidagi qulay o'ram: kalitlarni bo'lak-bo'lak
        # olib keladi va ularni birma-bir qaytaradi.
        async for key in redis.scan_iter(match=f"{prefix}:*", count=100):
            await redis.delete(key)
            removed += 1
    except RedisError as exc:
        # Kesh tozalanmay qolsa, eskirgan ma'lumot TTL tugagunicha
        # ko'rsatilishi mumkin — noqulay, lekin halokat emas.
        logger.warning("Keshni tozalab bo'lmadi (%s): %s", prefix, exc)
        return

    if removed:
        logger.info("Kesh tozalandi: %s (%s ta yozuv)", prefix, removed)
