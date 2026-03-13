__all__ = ["BookService"]


from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.books import Book
from src.schemas.books import IncomingBook, PatchBook, UpdateBook


class BookService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_book(self, book: IncomingBook, seller_id: int) -> Book:
        new_book = Book(
            title=book.title,
            author=book.author,
            year=book.year,
            pages=book.pages,
            seller_id=seller_id,
        )

        self.session.add(new_book)
        await self.session.flush()

        return new_book

    async def delete_book(self, book_id: int, seller_id: int) -> bool:
        book = await self.session.get(Book, book_id)

        if not book:
            return False

        self._check_ownership(book, seller_id)
        await self.session.delete(book)
        return True

    async def update_book(self, book_id: int, new_book_data: UpdateBook, seller_id: int) -> Book | None:
        if not (updated_book := await self.session.get(Book, book_id)):
            return None

        self._check_ownership(updated_book, seller_id)
        updated_book.title = new_book_data.title
        updated_book.author = new_book_data.author
        updated_book.pages = new_book_data.pages
        updated_book.year = new_book_data.year

        await self.session.flush()
        return updated_book

    async def partial_update_book(self, book_id: int, patched_book: PatchBook, seller_id: int) -> Book | None:
        if not (book := await self.session.get(Book, book_id)):
            return None

        self._check_ownership(book, seller_id)

        if patched_book.title is not None and patched_book.title != book.title:
            book.title = patched_book.title
        if patched_book.author is not None and patched_book.author != book.author:
            book.author = patched_book.author
        if patched_book.year is not None and patched_book.year != book.year:
            book.year = patched_book.year
        if patched_book.pages is not None and patched_book.pages != book.pages:
            book.pages = patched_book.pages

        await self.session.flush()
        return book

    @staticmethod
    def _check_ownership(book: Book, seller_id: int) -> None:
        if book.seller_id != seller_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to modify this book",
            )

    async def get_single_book(self, book_id: int) -> Book | None:
        return await self.session.get(Book, book_id)

    async def get_all_books(self) -> list[Book]:
        # Хотим видеть формат
        # books: [{"id": 1, "title": "blabla", ...., "year": 2023},{...}]

        query = select(Book)  # SELECT * FROM boocs_table;
        result = await self.session.execute(query)  # await session.execute(select(Book))

        return result.scalars().all()
