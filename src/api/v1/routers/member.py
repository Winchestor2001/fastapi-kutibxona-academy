"""A'zolar va autentifikatsiya endpoint'lari."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies import get_current_member, get_member_service
from src.database.models import Members
from src.database.session import get_session
from src.schemas.base_schemas import RefreshTokenSchema, TokenSchema
from src.schemas.member import (
    CreateMemberSchema,
    LoginMemberSchema,
    MemberDetailSchema,
)
from src.services.member_service import MemberService


router = APIRouter(
    prefix='/members',
    tags=['Members']
)


@router.post("/register")
async def create_member(
    data: CreateMemberSchema,
    session: AsyncSession = Depends(get_session),
    service: MemberService = Depends(get_member_service)
) -> TokenSchema:
    """Yangi a'zoni ro'yxatdan o'tkazadi va token juftligini qaytaradi.

    Email band bo'lsa — 409.
    """
    return await service.create(
        session=session,
        data=data
    )


@router.post("/login")
async def login_member(
    data: LoginMemberSchema,
    session: AsyncSession = Depends(get_session),
    service: MemberService = Depends(get_member_service)
) -> TokenSchema:
    """Email va parol bo'yicha kirish.

    Ma'lumotlar noto'g'ri bo'lsa — 401, a'zo bloklangan bo'lsa — 403.
    """
    return await service.login(
        session=session,
        data=data
    )


@router.post("/refresh")
async def refresh_tokens(
    data: RefreshTokenSchema,
    session: AsyncSession = Depends(get_session),
    service: MemberService = Depends(get_member_service)
) -> TokenSchema:
    """Refresh token evaziga yangi access + refresh juftligini beradi.

    Faqat `type` claim'i `refresh` bo'lgan token qabul qilinadi; access
    token yuborilsa — 401.
    """
    return await service.refresh(
        session=session,
        refresh_token=data.refresh_token
    )


@router.get("/me", response_model=MemberDetailSchema)
async def get_member_profile(
    current_member: Members = Depends(get_current_member),
):
    """Joriy a'zoning profili.

    `response_model` majburiy: usiz ORM obyekti to'g'ridan-to'g'ri
    serializatsiya qilinib, parol hash'i javobga tushib ketardi.
    """
    return current_member
