"""FastAPI dependency'lari: servislarni yig'ish va joriy foydalanuvchini aniqlash.

Loyihada ikkita mustaqil autentifikatsiya oqimi bor:

* **a'zolar (`Members`)** — JWT Bearer token (`get_current_member`);
* **adminlar (`Admins`)** — HTTP Basic Auth (`get_current_admin`).

Ular bir-biriga aralashmaydi: admin tokeni yo'q, a'zo esa Basic Auth bilan
admin endpoint'iga kira olmaydi.

Autentifikatsiyadan keyingi ikkinchi qadam — **avtorizatsiya**: adminning
aynan shu amalni bajarishga haqqi bormi? Buni `require_permission()` va
uning qarindoshlari hal qiladi (fayl oxirida)."""

import jwt
from fastapi import Depends, HTTPException, Security
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBasic,
    HTTPBasicCredentials,
    HTTPBearer,
)
from sqlalchemy.ext.asyncio import AsyncSession
from starlette import status

from loggers import get_logger
from src.core.exceptions import ForbiddenError, NotFoundError, UnauthorizedError
from src.core.permissions import Permission, admin_has_permission
from src.core.security import get_member_id_from_token
from src.database.models import Admins, Members
from src.database.session import get_session
from src.repositories.admin import AdminRepo
from src.repositories.author import AuthorRepo
from src.repositories.book import BookRepo
from src.repositories.loan import LoanRepo
from src.repositories.member import MemberRepo
from src.repositories.role import RoleRepo
from src.services.admin_service import AdminService
from src.services.author_service import AuthorService
from src.services.book_service import BookService
from src.services.loan_service import LoanService
from src.services.member_service import MemberService
from src.services.role_service import RoleService

logger = get_logger(__name__)


def get_admin_service() -> AdminService:
    """`AdminService` ni kerakli repozitoriylar bilan yig'adi."""
    return AdminService(admin_repo=AdminRepo())


def get_author_service() -> AuthorService:
    """`AuthorService` ni kerakli repozitoriylar bilan yig'adi."""
    return AuthorService(author_repo=AuthorRepo(), book_repo=BookRepo())


def get_member_service() -> MemberService:
    """`MemberService` ni kerakli repozitoriylar bilan yig'adi."""
    return MemberService(member_repo=MemberRepo())


def get_book_service() -> BookService:
    """`BookService` ni kerakli repozitoriylar bilan yig'adi."""
    return BookService(
        book_repo=BookRepo(),
        author_repo=AuthorRepo(),
        loan_repo=LoanRepo(),
    )


def get_loan_service() -> LoanService:
    """`LoanService` ni kerakli repozitoriylar bilan yig'adi."""
    return LoanService(loan_repo=LoanRepo(), book_repo=BookRepo())


def get_role_service() -> RoleService:
    """`RoleService` ni kerakli repozitoriylar bilan yig'adi."""
    return RoleService(role_repo=RoleRepo(), admin_repo=AdminRepo())


# `HTTPBearer` "Authorization: Bearer <token>" sarlavhasini o'zi parslaydi va
# faqat token qismini beradi. `auto_error=False` — token yo'qligida javobni
# o'zimiz shakllantiramiz (bir xil 401 xabar, WWW-Authenticate bilan).
access_token_scheme = HTTPBearer(scheme_name="access-token", auto_error=False)


async def get_current_member(
    credentials: HTTPAuthorizationCredentials | None = Security(access_token_scheme),
    session: AsyncSession = Depends(get_session),
    service: MemberService = Depends(get_member_service),
) -> Members:
    """Access token bo'yicha joriy a'zoni qaytaradi.

    Himoyalangan endpoint'larda `Depends(get_current_member)` sifatida
    ishlatiladi. Token bilan bog'liq har qanday muammo bir xil 401 beradi —
    aks holda javob matni bo'yicha tokenning qaysi qismi noto'g'riligini
    aniqlab olish mumkin bo'lardi.

    Raises:
        HTTPException: 401 — token yo'q, yaroqsiz, muddati o'tgan, turi
            noto'g'ri yoki a'zo o'chirilgan; 403 — a'zo bloklangan.
    """

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token invalid or expired",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        # Token umuman yuborilmagani — odatiy holat (mijoz hali kirmagan),
        # shuning uchun `warning` emas, `debug`.
        logger.debug("Himoyalangan endpoint'ga tokensiz murojaat")
        raise credentials_exception

    try:
        member_id = get_member_id_from_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        # Tokenning o'zi logga yozilmaydi — u qo'lga tushsa, parol bilan
        # teng kuchga ega bo'ladi. Faqat rad etilish sababi yoziladi.
        logger.warning("Access token qabul qilinmadi: %s", exc)
        raise credentials_exception

    # Token yaroqli, lekin a'zo o'chirilgan bo'lishi mumkin — bu ham 401.
    try:
        member = await service.get_by_id(session=session, member_id=member_id)
    except NotFoundError:
        logger.warning("Token yaroqli, lekin a'zo topilmadi: id=%s", member_id)
        raise credentials_exception

    # Bloklangan a'zo: kim ekani aniq, lekin ruxsati yo'q — 403.
    if not member.is_active:
        logger.warning("Bloklangan a'zo so'rov yubordi: id=%s", member.id)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Member is inactive",
        )

    return member


# `HTTPBasic` "Authorization: Basic <base64(login:parol)>" sarlavhasini o'zi
# ochib beradi. `auto_error=False` — sarlavha yo'qligida javobni o'zimiz
# shakllantiramiz, shunda 401 har doim bir xil ko'rinishda bo'ladi.
basic_auth_scheme = HTTPBasic(
    scheme_name="admin-basic-auth",
    realm="Admin area",
    auto_error=False,
)


async def get_current_admin(
    credentials: HTTPBasicCredentials | None = Security(basic_auth_scheme),
    session: AsyncSession = Depends(get_session),
    service: AdminService = Depends(get_admin_service),
) -> Admins:
    """Basic Auth sarlavhasi bo'yicha joriy adminni qaytaradi.

    Har bir so'rovda login va parol qaytadan tekshiriladi — Basic Auth'da
    sessiya ham, token ham yo'q. Bu qimmatroq (har safar Argon2 tekshiruvi),
    lekin oddiy: server tomonda saqlanadigan holat umuman yo'q.

    `WWW-Authenticate: Basic` sarlavhasi majburiy — brauzer aynan shu
    sarlavhani ko'rgach login/parol oynasini chiqaradi.

    Raises:
        HTTPException: 401 — sarlavha yo'q yoki login/parol noto'g'ri;
            403 — admin bloklangan.
    """

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Incorrect username or password",
        headers={"WWW-Authenticate": 'Basic realm="Admin area"'},
    )

    if credentials is None:
        logger.debug("Admin endpoint'iga Basic Auth sarlavhasisiz murojaat")
        raise credentials_exception

    try:
        return await service.authenticate(
            session=session,
            username=credentials.username,
            password=credentials.password,
        )
    except UnauthorizedError:
        # Urinish `AdminService.authenticate()` da allaqachon loglangan —
        # bu yerda takrorlanmaydi.
        #
        # Servisning `UnauthorizedError` i global handler orqali o'tsa,
        # 401 ga `WWW-Authenticate: Bearer` qo'shilib ketardi. Shuning uchun
        # bu yerda ushlab, Basic sxemasiga mos javobga almashtiramiz.
        raise credentials_exception
    except ForbiddenError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=exc.detail,
        )


# --------------------------------------------------------------------------
# Avtorizatsiya: ruxsatga asoslangan dependency'lar
# --------------------------------------------------------------------------
#
# Quyidagi uchtasi — dependency emas, **dependency yasovchi fabrika**. Ular
# chaqirilganda ichkaridagi `dependency` funksiyasini qaytaradi, FastAPI esa
# aynan o'shani bajaradi:
#
#     @router.delete("/{book_id}")
#     async def delete_book(
#         admin: Admins = Depends(require_permission(Permission.BOOK_DELETE)),
#     ): ...
#
# Ya'ni `Depends()` ichida funksiya CHAQIRILADI (`(...)` bilan) — chunki
# unga parametr (ruxsat kodi) uzatish kerak. Oddiy `Depends(get_current_admin)`
# da esa qavs yo'q: u tayyor dependency.
#
# Ichkaridagi `dependency` ning o'zi ham `Depends(get_current_admin)` ga
# tayanadi — dependency'lar zanjiri shunday tuziladi. FastAPI bitta so'rovda
# bir xil dependency'ni faqat bir marta bajaradi (`use_cache=True`, standart
# qiymat), shuning uchun bitta endpoint'da nechta `require_*` bo'lsa ham,
# Argon2 parol tekshiruvi bir martagina ishlaydi.


def require_all(*codes: Permission):
    """Sanab o'tilgan **barcha** ruxsatlarni talab qiladigan dependency yasaydi.

    Args:
        *codes: Kerakli ruxsat kodlari.

    Returns:
        FastAPI dependency: muvaffaqiyat bo'lsa joriy adminni qaytaradi.

    Raises:
        HTTPException: 403 — kamida bitta ruxsat yetishmayapti.
    """

    async def dependency(
        current_admin: Admins = Depends(get_current_admin),
    ) -> Admins:
        missing = [
            code for code in codes if not admin_has_permission(current_admin, code)
        ]

        if missing:
            # Rad etilgan urinishlar loglanadi: RBAC'ni sozlashdagi xatoni
            # ham, haqiqiy suiiste'mol urinishini ham shu yozuvlar orqali
            # topiladi.
            logger.warning(
                "Ruxsat yetarli emas: admin_id=%s kerak=%s",
                current_admin.id,
                missing,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing permissions: {', '.join(missing)}",
            )

        return current_admin

    return dependency


def require_any(*codes: Permission):
    """Sanab o'tilganlardan **kamida bittasi** yetarli bo'lgan dependency yasaydi.

    Bitta endpoint bir nechta stsenariyga xizmat qilganda asqotadi.

    Raises:
        HTTPException: 403 — birorta ham ruxsat yo'q.
    """

    async def dependency(
        current_admin: Admins = Depends(get_current_admin),
    ) -> Admins:
        if not any(admin_has_permission(current_admin, code) for code in codes):
            logger.warning(
                "Ruxsat yetarli emas: admin_id=%s kerak (kamida bittasi)=%s",
                current_admin.id,
                list(codes),
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of: {', '.join(codes)}",
            )

        return current_admin

    return dependency


def require_permission(code: Permission):
    """Bitta ruxsatni talab qiladi — eng ko'p ishlatiladigan holat uchun qoplama.

    `require_all(code)` bilan bir xil, lekin endpoint imzosida niyat
    aniqroq ko'rinadi.
    """
    return require_all(code)
