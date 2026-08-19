"""ORM modellari.

Barcha modellar shu yerda import qilinadi — bu `Base.metadata` to'liq
to'lishini kafolatlaydi (Alembic autogenerate va `create_all` uchun zarur)
hamda `relationship()` dagi satrli havolalar hal bo'lishini ta'minlaydi.
"""

from src.database.models.admin import Admins
from src.database.models.author import Authors
from src.database.models.book import Books
from src.database.models.loan import Loans
from src.database.models.member import Members

__all__ = [
    "Admins",
    "Authors", 
    "Members", 
    "Books", 
    "Loans"
]
