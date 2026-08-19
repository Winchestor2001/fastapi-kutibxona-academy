"""Parol hashlash va JWT token bilan ishlash.

Ikki xil token ishlatiladi:

* **access**  — qisqa muddatli, har bir himoyalangan so'rovda yuboriladi;
* **refresh** — uzoq muddatli, faqat yangi juftlik olish uchun.

Har bir token'ning payload'ida `type` claim'i bor va u `decode_token()` da
tekshiriladi, shuning uchun refresh token bilan himoyalangan endpoint'ga
kirib bo'lmaydi va aksincha.
"""

from datetime import timedelta, datetime, UTC
from functools import lru_cache

from pwdlib import PasswordHash
import jwt

from src.config import settings


ACCESS_TOKEN_TYPE = "access"
REFRESH_TOKEN_TYPE = "refresh"

# Tavsiya etilgan algoritm (hozirda Argon2) — pwdlib versiyasi bilan birga
# yangilanadi va eski hash'larni ham tekshira oladi.
password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Ochiq parolni bazada saqlash uchun hashlaydi."""
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Ochiq parol saqlangan hash'ga mos kelishini tekshiradi."""
    return password_hash.verify(password, hashed_password)


# Foydalanuvchi topilmaganda ham tekshirishga xuddi shuncha vaqt ketishi uchun
# ishlatiladigan "soxta" hash. Bir marta hisoblanadi va keshlanadi.
_DUMMY_PASSWORD = "timing-attack-mitigation-placeholder"


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    """Soxta parol hash'ini bir marta hisoblab, keshlab qo'yadi."""
    return hash_password(_DUMMY_PASSWORD)


def waste_password_time() -> None:
    """Bir marta bekorga parol tekshiradi — vaqt bo'yicha hujumga qarshi.

    Login topilmasa, kod darrov `401` qaytarsa, javob mavjud login uchun
    javobdan sezilarli tez keladi (Argon2 tekshiruvi ~50 ms). Hujumchi shu
    farqni o'lchab qaysi loginlar mavjudligini aniqlay oladi. Shuning uchun
    foydalanuvchi topilmaganda ham xuddi shuncha ish bajariladi.
    """
    verify_password(_DUMMY_PASSWORD, _dummy_hash())


def _create_token(member_id: int, token_type: str, expires_minutes: int) -> str:
    """Berilgan tur va muddat bilan JWT yasaydi.

    Args:
        member_id: Token egasi bo'lgan a'zoning ID'si (`sub` claim'iga tushadi).
        token_type: `ACCESS_TOKEN_TYPE` yoki `REFRESH_TOKEN_TYPE`.
        expires_minutes: Amal qilish muddati, minutlarda.
    """
    now = datetime.now(UTC)

    payload = {
        # JWT standarti bo'yicha `sub` — satr bo'lishi kerak.
        "sub": str(member_id),
        "type": token_type,
        "iat": now,
        "exp": now + timedelta(minutes=expires_minutes),
    }
    return jwt.encode(
        payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM
    )


def create_access_token(member_id: int) -> str:
    """Himoyalangan endpoint'lar uchun qisqa muddatli token yasaydi."""
    return _create_token(
        member_id,
        ACCESS_TOKEN_TYPE,
        settings.JWT_ACCESS_TOKEN_EXPIRED_MINUTE,
    )


def create_refresh_token(member_id: int) -> str:
    """Yangi juftlik olish uchun uzoq muddatli token yasaydi."""
    return _create_token(
        member_id,
        REFRESH_TOKEN_TYPE,
        settings.JWT_REFRESH_TOKEN_EXPIRED_MINUTE,
    )


def decode_token(token: str, expected_type: str = ACCESS_TOKEN_TYPE) -> dict:
    """Imzo, muddat va token turini tekshirib, payload'ni qaytaradi.

    Args:
        token: Tekshiriladigan JWT.
        expected_type: Kutilayotgan `type` claim'i.

    Returns:
        Dekodlangan payload.

    Raises:
        jwt.PyJWTError: Imzo noto'g'ri, muddati o'tgan, majburiy claim
            yetishmaydi yoki token turi kutilganidan boshqa bo'lsa.
    """
    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        options={
            "require": ["exp", "iat", "sub"],
        },
    )

    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError(f"Expected {expected_type} token")

    return payload


def get_member_id_from_token(
    token: str, expected_type: str = ACCESS_TOKEN_TYPE
) -> int:
    """Tokenni tekshiradi va `sub` claim'ini `int` ga o'giradi.

    `int()` xatosi ham `InvalidTokenError` ga o'raladi, aks holda u
    `ValueError` bo'lib chiqib ketardi va 401 o'rniga 400 qaytarilardi.

    Raises:
        jwt.InvalidTokenError: Token yaroqsiz yoki `sub` son emas.
    """
    payload = decode_token(token, expected_type=expected_type)

    try:
        return int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise jwt.InvalidTokenError("Invalid subject claim") from exc
