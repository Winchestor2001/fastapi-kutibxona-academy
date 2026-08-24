"""API v1 — barcha router'lar shu yerda bitta router'ga yig'iladi."""

from fastapi import APIRouter

from src.api.v1.routers.admin import router as admin_routers
from src.api.v1.routers.author import router as author_routers
from src.api.v1.routers.book import router as book_routers
from src.api.v1.routers.loan import router as loan_routers
from src.api.v1.routers.member import router as member_routers
from src.api.v1.routers.role import router as role_routers

main_routers = APIRouter()

main_routers.include_router(author_routers)
main_routers.include_router(member_routers)
main_routers.include_router(book_routers)
main_routers.include_router(loan_routers)
main_routers.include_router(admin_routers)
main_routers.include_router(role_routers)
