from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import Members
from src.api.v1.dependencies import get_member_service, get_current_member
from src.database.session import get_session

from src.schemas.member import CreateMemberSchema, MemberDetailSchema, LoginMemberSchema
from src.schemas.base_schemas import TokenSchema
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
    return await service.create(
        session=session,
        data=data
    )


@router.post("/login")
async def login_member(
    data: LoginMemberSchema,
    session: AsyncSession = Depends(get_session),
    service: MemberService = Depends(get_member_service)
):
    return await service.create(
        session=session,
    )


@router.get("/me")
async def get_member_profile(
    current_member: Members = Depends(get_current_member),
    session: AsyncSession = Depends(get_session),
    service: MemberService = Depends(get_member_service)
):
    return current_member