"""Adminlar bilan bog'liq biznes mantiq.

A'zolardan farqli o'laroq adminlar **JWT ishlatmaydi**: har bir so'rovda
login va parol HTTP Basic sxemasi orqali yuboriladi va shu yerda
tekshiriladi. Shuning uchun bu servisda `login()`/`refresh()` emas,
`authenticate()` metodi bor.
"""

import secrets

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
)
from src.core.security import hash_password, verify_password, waste_password_time
from src.database.models import Admins
from src.repositories.admin import AdminRepo
from src.schemas.admin import CreateAdminSchema, UpdateAdminSchema


class AdminService:
    """Admin ustidagi amallar: yaratish, autentifikatsiya, CRUD."""

    def __init__(self, admin_repo: AdminRepo):
        self.admin_repo = admin_repo

    async def create(self, session: AsyncSession, data: CreateAdminSchema) -> Admins:
        """Yangi admin yaratadi.

        Args:
            session: Faol baza sessiyasi.
            data: Login, F.I.Sh. va ochiq parol.

        Returns:
            Saqlangan admin obyekti.

        Raises:
            ConflictError: Bunday login allaqachon band.
        """
        existing = await self.admin_repo.get_by_username(
            session=session, username=data.username
        )

        if existing:
            raise ConflictError("Admin already exists")

        try:
            admin = Admins(
                username=data.username,
                full_name=data.full_name,
                password=hash_password(data.password),
            )
            admin = await self.admin_repo.create(session=session, data=admin)
            await session.commit()
            await session.refresh(admin)
        except Exception:
            await session.rollback()
            raise

        return admin

    async def authenticate(
        self, session: AsyncSession, username: str, password: str
    ) -> Admins:
        """Basic Auth'dan kelgan login/parol juftligini tekshiradi.

        Login topilmagani va parol noto'g'riligi bir xil xabar bilan
        qaytariladi — hujumchi qaysi loginlar mavjudligini bilib olmasligi
        uchun. Login topilmasa ham `waste_password_time()` chaqiriladi, aks
        holda javob vaqti farqi shu ma'lumotni oshkor qilardi.

        Args:
            session: Faol baza sessiyasi.
            username: Basic Auth'dagi login.
            password: Basic Auth'dagi ochiq parol.

        Returns:
            Autentifikatsiyadan o'tgan admin.

        Raises:
            UnauthorizedError: Login yoki parol noto'g'ri.
            ForbiddenError: Admin bloklangan.
        """
        admin = await self.admin_repo.get_by_username(
            session=session, username=username
        )

        if admin is None:
            waste_password_time()
            raise UnauthorizedError("Incorrect username or password")

        # `compare_digest` — loginni belgima-belgi taqqoslashda erta chiqib
        # ketmaydi. Bu yerda ortiqchadek, chunki login bazadan aynan shu
        # shart bilan olingan; lekin bu odat keyinchalik statik (hardcoded)
        # login bilan solishtirganda ham to'g'ri kod yozishga o'rgatadi.
        username_ok = secrets.compare_digest(
            admin.username.encode("utf-8"), username.encode("utf-8")
        )
        password_ok = verify_password(password, admin.password)

        if not (username_ok and password_ok):
            raise UnauthorizedError("Incorrect username or password")

        if not admin.is_active:
            raise ForbiddenError("Admin is inactive")

        return admin

    async def get_all(self, session: AsyncSession) -> list[Admins]:
        """Barcha adminlar ro'yxatini qaytaradi."""
        return await self.admin_repo.get_all(session=session)

    async def get_by_id(self, session: AsyncSession, admin_id: int) -> Admins:
        """ID bo'yicha adminni qaytaradi.

        Raises:
            NotFoundError: Bunday admin yo'q.
        """
        admin = await self.admin_repo.get_by_id(session=session, admin_id=admin_id)

        if admin is None:
            raise NotFoundError("Admin not found")

        return admin

    async def update(
        self, session: AsyncSession, admin_id: int, data: UpdateAdminSchema
    ) -> Admins:
        """Adminni qisman yangilaydi.

        Faqat so'rovda kelgan maydonlar tegiladi (`exclude_unset=True`),
        shuning uchun `null` yuborilmagan maydonlar eski qiymatida qoladi.
        Parol kelgan bo'lsa — ochiq holda emas, hashlanib saqlanadi.

        Raises:
            NotFoundError: Bunday admin yo'q.
        """
        admin = await self.get_by_id(session=session, admin_id=admin_id)
        payload = data.model_dump(exclude_unset=True)

        if "password" in payload:
            payload["password"] = hash_password(payload["password"])

        try:
            for field, value in payload.items():
                setattr(admin, field, value)

            admin = await self.admin_repo.update(session=session, data=admin)
            await session.commit()
            await session.refresh(admin)
        except Exception:
            await session.rollback()
            raise

        return admin

    async def delete(
        self, session: AsyncSession, admin_id: int, current_admin_id: int
    ) -> None:
        """Adminni o'chiradi.

        Ikkita himoya bor:

        1. Admin o'zini o'chira olmaydi — bu tasodifiy "o'z-o'zini
           qulflab qo'yish" ning eng keng tarqalgan sababi.
        2. Oxirgi admin o'chirilmaydi — aks holda tizimga hech kim
           kira olmay qoladi va faqat baza orqali tiklash mumkin bo'ladi.

        Raises:
            NotFoundError: Bunday admin yo'q.
            ConflictError: O'zini yoki oxirgi adminni o'chirishga urinish.
        """
        if admin_id == current_admin_id:
            raise ConflictError("Admin cannot delete itself")

        admin = await self.get_by_id(session=session, admin_id=admin_id)

        if await self.admin_repo.count(session=session) <= 1:
            raise ConflictError("Cannot delete the last admin")

        try:
            await self.admin_repo.delete(session=session, admin=admin)
            await session.commit()
        except Exception:
            await session.rollback()
            raise
