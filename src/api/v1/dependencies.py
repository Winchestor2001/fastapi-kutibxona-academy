from fastapi import Depends, HTTPException, Security
from fastapi.security import OAuth2PasswordBearer, APIKeyHeader
from sqlalchemy.ext.asyncio import AsyncSession
from starlette import status

from src.database.models import Members
from src.database.session import get_session
from src.core.security import decode_token
from src.repositories.author import AuthorRepo
from src.repositories.member import MemberRepo
from src.services.author_service import AuthorService
from src.services.member_service import MemberService


def get_author_service() -> AuthorService:
    author_repo = AuthorRepo()
    return AuthorService(author_repo=author_repo)


def get_member_service() -> MemberService:
    member_repo = MemberRepo()
    return MemberService(member_repo=member_repo)


access_token_header = APIKeyHeader(name="Authorization", scheme_name="access-token")
# refresh_token_header = APIKeyHeader(name="Authorization", scheme_name="refresh-token")
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/members/login"
)


async def get_current_member(
    token: str = Security(access_token_header),
    session: AsyncSession = Depends(get_session),
    service: MemberService = Depends(get_member_service),
) -> Members:

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token invalid or expired",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = decode_token(token)

        member_id = payload.get("sub")

        if member_id is None:
            raise credentials_exception

        member_id = int(member_id)

    except Exception:
        raise credentials_exception

    member = await service.get_by_id(
        session=session,
        member_id=member_id,
    )

    if member is None:
        raise credentials_exception

    return member