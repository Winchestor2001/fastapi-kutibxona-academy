"""A'zolar va autentifikatsiya bilan bog'liq biznes mantiq."""

import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from loggers import get_logger
from src.core.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
)
from src.core.security import (
    REFRESH_TOKEN_TYPE,
    create_access_token,
    create_refresh_token,
    get_member_id_from_token,
    hash_password,
    verify_password,
)
from src.database.models import Members
from src.repositories.member import MemberRepo
from src.schemas.member import CreateMemberSchema, LoginMemberSchema

logger = get_logger(__name__)


class MemberService:
    """A'zo ustidagi amallar: ro'yxatdan o'tish, login, token yangilash."""

    def __init__(self, member_repo: MemberRepo):
        self.member_repo = member_repo

    @staticmethod
    def _issue_tokens(member_id: int) -> dict[str, str]:
        """Access va refresh tokenlarning yangi juftligini yasaydi."""
        return {
            "access_token": create_access_token(member_id),
            "refresh_token": create_refresh_token(member_id),
            "token_type": "bearer",
        }

    async def create(self, session: AsyncSession, data: CreateMemberSchema):
        """Yangi a'zoni ro'yxatdan o'tkazadi va darrov token beradi.

        Takrorlanish faqat `email` bo'yicha tekshiriladi — bazada unikal
        bo'lgan yagona ustun shu. `full_name` bo'yicha tekshirish ismdosh
        odamlarni ro'yxatdan o'tkazmay qo'ygan bo'lardi.

        Raises:
            ConflictError: Bu email allaqachon band.
        """
        existing_member = await self.member_repo.get_by_email(
            session=session, member_email=data.email
        )

        if existing_member:
            raise ConflictError("Member already exists")

        try:
            member = Members(
                full_name=data.full_name,
                email=data.email,
                password=hash_password(data.password),
            )

            member = await self.member_repo.create(session=session, data=member)
            await session.commit()
            await session.refresh(member)
        except Exception:
            await session.rollback()
            raise

        return self._issue_tokens(member.id)

    async def login(self, session: AsyncSession, data: LoginMemberSchema):
        """Email va parolni tekshirib, token juftligini qaytaradi.

        A'zo topilmagani va parol noto'g'riligi bir xil xabar bilan
        qaytariladi — qaysi emaillar ro'yxatdan o'tganini bilib olmasliklari
        uchun.

        Raises:
            UnauthorizedError: Email yoki parol noto'g'ri.
            ForbiddenError: A'zo bloklangan.
        """
        member = await self.member_repo.get_by_email(
            session=session, member_email=data.email
        )
        logger.debug("Member email: %s", member)
        logger.info("Member email: %s", member)
        logger.warning("Member email: %s", member)
        logger.error("Member email: %s", member)

        if member is None or not verify_password(data.password, member.password):
            raise UnauthorizedError("Incorrect email or password")

        if not member.is_active:
            raise ForbiddenError("Member is inactive")

        return self._issue_tokens(member.id)

    async def refresh(self, session: AsyncSession, refresh_token: str):
        """Refresh token evaziga yangi juftlik beradi.

        Token turi ham tekshiriladi, shuning uchun access token bilan
        yangilash ishlamaydi. A'zo tokendan keyin o'chirilgan yoki
        bloklangan bo'lishi mumkin — shuning uchun baza qayta so'raladi.

        Raises:
            UnauthorizedError: Token yaroqsiz, muddati o'tgan yoki a'zo yo'q.
            ForbiddenError: A'zo bloklangan.
        """
        try:
            member_id = get_member_id_from_token(
                refresh_token, expected_type=REFRESH_TOKEN_TYPE
            )
        except jwt.PyJWTError:
            raise UnauthorizedError("Refresh token invalid or expired")

        member = await self.member_repo.get_by_id(session, member_id=member_id)

        if member is None:
            raise UnauthorizedError("Refresh token invalid or expired")

        if not member.is_active:
            raise ForbiddenError("Member is inactive")

        return self._issue_tokens(member.id)

    async def get_by_id(self, session: AsyncSession, member_id: int) -> Members:
        """ID bo'yicha a'zoni qaytaradi.

        Raises:
            NotFoundError: A'zo topilmadi.
        """
        member = await self.member_repo.get_by_id(session, member_id=member_id)
        if not member:
            raise NotFoundError("Member not found")
        return member

    async def get_by_name(self, session: AsyncSession, member_name: str) -> Members:
        """Ism bo'yicha a'zoni qaytaradi.

        Raises:
            NotFoundError: A'zo topilmadi.
        """
        member = await self.member_repo.get_by_name(session, member_name=member_name)
        if not member:
            raise NotFoundError("Member not found")
        return member

    async def get_by_email(self, session: AsyncSession, member_email: str) -> Members:
        """Email bo'yicha a'zoni qaytaradi.

        Raises:
            NotFoundError: A'zo topilmadi.
        """
        member = await self.member_repo.get_by_email(session, member_email=member_email)
        if not member:
            raise NotFoundError("Member not found")
        return member
