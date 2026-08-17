from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies import get_author_service
from src.database.session import get_session

from src.schemas.author import CreateAuthorSchema, AuthorDetailSchema, UpdateAuthorSchema
from src.services.author_service import AuthorService


router = APIRouter(
    prefix='/authors',
    tags=['Authors']
)


@router.post("")
async def create_author(
    data: CreateAuthorSchema,
    session: AsyncSession = Depends(get_session),
    service: AuthorService = Depends(get_author_service)
):
    return await service.create(
        session=session,
        data=data
    )


@router.get("")
async def get_all_authors(
    session: AsyncSession = Depends(get_session),
    service: AuthorService = Depends(get_author_service)
):
    return await service.get_all(
        session=session
    )


@router.patch("/{author_id}")
async def update_author(
    author_id: int,
    data: UpdateAuthorSchema,
    session: AsyncSession = Depends(get_session),
    service: AuthorService = Depends(get_author_service)
):
    return await service.update(
        session=session,
        author_id=author_id,
        data=data
    )


@router.get("/{author_id}")
async def get_author(
    author_id: int,
    session: AsyncSession = Depends(get_session),
    service: AuthorService = Depends(get_author_service)
):
    return await service.get_by_id(session=session, author_id=author_id)


@router.delete("/{author_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_author(
    author_id: int,
    session: AsyncSession = Depends(get_session),
    service: AuthorService = Depends(get_author_service)
):
    await service.delete(session=session, author_id=author_id)
