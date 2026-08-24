"""Ijara endpoint'lari.

A'zo endpoint'lari token talab qiladi va faqat joriy a'zoning o'z ijaralari
bilan ishlaydi — a'zo ID'si so'rovdan emas, tokendan olinadi.

Bundan tashqari bitta admin endpoint'i bor: `GET /loans/all` barcha
a'zolarning ijaralarini ko'rsatadi va `loan:read:all` ruxsatini talab
qiladi. Ruxsat kodida "all" qamrovi bejiz emas — u aynan "o'zinikini emas,
hammanikini o'qish" degan qo'shimcha huquqni bildiradi.
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies import (
    get_current_member,
    get_loan_service,
    require_permission,
)
from src.core.permissions import Permission
from src.database.models import Admins, Members
from src.database.session import get_session
from src.schemas.loan import CreateLoanSchema, LoanDetailSchema
from src.services.loan_service import LoanService


router = APIRouter(
    prefix='/loans',
    tags=['Loans']
)


@router.post(
    "",
    response_model=LoanDetailSchema,
    status_code=status.HTTP_201_CREATED,
)
async def create_loan(
    data: CreateLoanSchema,
    session: AsyncSession = Depends(get_session),
    service: LoanService = Depends(get_loan_service),
    current_member: Members = Depends(get_current_member),
):
    """Kitobni ijaraga oladi.

    Kitob topilmasa — 404, allaqachon kimningdir qo'lida bo'lsa — 409.
    """
    return await service.create(
        session=session,
        member_id=current_member.id,
        data=data
    )


@router.get("", response_model=list[LoanDetailSchema])
async def get_my_loans(
    active_only: bool = Query(default=False),
    session: AsyncSession = Depends(get_session),
    service: LoanService = Depends(get_loan_service),
    current_member: Members = Depends(get_current_member),
):
    """Joriy a'zoning ijaralari.

    Args:
        active_only: `true` bo'lsa, faqat qaytarilmagan kitoblar.
    """
    return await service.get_by_member_id(
        session=session,
        member_id=current_member.id,
        active_only=active_only
    )


# Bu endpoint `GET /loans/{loan_id}` dan OLDIN turishi shart. Starlette
# yo'llarni yozilish tartibida solishtiradi: `{loan_id}` oldinroq bo'lsa,
# "all" satri unga mos kelib qolib, `int` ga aylantirishda 422 chiqardi.
@router.get("/all", response_model=list[LoanDetailSchema])
async def get_all_loans(
    member_id: int | None = Query(default=None, gt=0),
    active_only: bool = Query(default=False),
    session: AsyncSession = Depends(get_session),
    service: LoanService = Depends(get_loan_service),
    current_admin: Admins = Depends(require_permission(Permission.LOAN_READ_ALL)),
):
    """Barcha a'zolarning ijaralari — admin paneli.

    `loan:read:all` ruxsatiga ega admin (Basic Auth) talab qilinadi.

    Args:
        member_id: Berilsa — faqat shu a'zoning ijaralari.
        active_only: `true` bo'lsa, faqat qaytarilmagan kitoblar.
    """
    return await service.get_all(
        session=session,
        member_id=member_id,
        active_only=active_only,
    )


@router.get("/{loan_id}", response_model=LoanDetailSchema)
async def get_loan(
    loan_id: int,
    session: AsyncSession = Depends(get_session),
    service: LoanService = Depends(get_loan_service),
    current_member: Members = Depends(get_current_member),
):
    """Bitta ijara yozuvi. Begona ijara ham 404 sifatida ko'rinadi."""
    return await service.get_by_id(
        session=session,
        member_id=current_member.id,
        loan_id=loan_id
    )


@router.post("/{loan_id}/return", response_model=LoanDetailSchema)
async def return_loan(
    loan_id: int,
    session: AsyncSession = Depends(get_session),
    service: LoanService = Depends(get_loan_service),
    current_member: Members = Depends(get_current_member),
):
    """Kitobni qaytaradi. Allaqachon qaytarilgan bo'lsa — 409."""
    return await service.return_book(
        session=session,
        member_id=current_member.id,
        loan_id=loan_id
    )
