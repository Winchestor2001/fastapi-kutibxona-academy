from fastapi import APIRouter
from src.api.v1.routers.author import router as author_routers
from src.api.v1.routers.member import router as member_routers

main_routers = APIRouter()

main_routers.include_router(author_routers)
main_routers.include_router(member_routers)