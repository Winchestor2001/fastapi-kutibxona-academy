from sqlalchemy.ext.asyncio import AsyncSession

from src.core.security import hash_password, create_access_token
from src.database.models import Members
from src.repositories.member import MemberRepo
from src.schemas.member import CreateMemberSchema


class MemberService:
    def __init__(self, member_repo: MemberRepo):
        self.member_repo = member_repo

    async def create(self, session: AsyncSession, data: CreateMemberSchema):
        existing_member_full_name = await self.member_repo.get_by_name(
            session=session, member_name=data.full_name
        )
        existing_member_email = await self.member_repo.get_by_email(
            session=session, member_email=data.email
        )

        if existing_member_full_name and existing_member_email:
            raise ValueError("Member already exists")

        try:
            member = Members(
                full_name=data.full_name,
                email=data.email,
                password=hash_password(data.password),
            )

            member = await self.member_repo.create(session=session, data=member)
            await session.commit()
            await session.refresh(member)

            token = create_access_token(member.id)

            return {
                "access_token": token,
                "token_type": "bearer",
            }
        except Exception:
            await session.rollback()
            raise

    async def get_by_id(self, session: AsyncSession, member_id: int) -> Members:
        member = await self.member_repo.get_by_id(session, member_id=member_id)
        if not member:
            raise ValueError("Member not found")
        return member

    async def get_by_name(
            self, session: AsyncSession, member_name: str
    ) -> Members | None:
        member = await self.member_repo.get_by_name(session, member_name=member_name)
        if not member:
            raise ValueError("Member not found")
        return member

    async def get_by_email(
            self, session: AsyncSession, member_email: str
    ) -> Members | None:
        member = await self.member_repo.get_by_email(session, member_email=member_email)
        if not member:
            raise ValueError("Member not found")
        return member
