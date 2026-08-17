from repositories.author import AuthorRepo
from src.repositories.book import BookRepo
from src.schemas.book import CreateBookschema, BookDetailSchema

class BookService:
    def __init__(self, book_repo: BookRepo, member_repo: AuthorRepo) -> None:
        self.book_repo = book_repo
        self.member_repo = member_repo

    async def create(self, data: CreateBookschema) -> BookDetailSchema:
        self.member_repo.get_by_id(id=data.author_id)
        self.book_repo.create()
        return BookDetailSchema.model_validate()