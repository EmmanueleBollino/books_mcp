from typing import Optional, List
from pydantic import BaseModel, Field
from fastmcp import FastMCP
from src.repos.books_repo import BooksRepository


# ---------- Response models ----------
class BookOut(BaseModel):
    ID: str
    Title: str
    Authors: List[str] = Field(default_factory=list)
    Description: str = ""
    Category: List[str] = Field(default_factory=list)
    Publisher: str = ""
    Price: float | None = None
    PubMonth: int | None = None
    PubYear: int | None = None


class BooksPage(BaseModel):
    page: int
    page_size: int
    total: int
    items: List[BookOut]


# ---------- Registration function ----------
def register_books(mcp: FastMCP, repo: BooksRepository, max_list_limit: int = 1000):
    """
    Registers Books tools & resources on a FastMCP instance.

    Filters:
      - author -> matches any token in Authors (comma-split), case-insensitive, substring
      - genre  -> matches any token in Category (comma-split), case-insensitive, substring
      - year   -> exact match on PubYear (int)
      - title_contains -> substring match on Title (case-insensitive)

    Resources:
      - books://dataset            (snapshot; capped by max_list_limit)
      - books://book?id=<ID>       (single book)

    Tools:
      - list_books(...)
      - get_book_by_id(id)
    """

    @mcp.tool
    def list_books(
        author: Optional[str] = None,
        genre: Optional[str] = None,
        year: Optional[int] = None,
        title_contains: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> BooksPage:
        """List books with filters + pagination.

        - author/genre search across comma-split tokens (case-insensitive, substring)
        - year is exact match
        - title_contains is case-insensitive substring
        """
        # guardrails
        page = max(1, int(page))
        page_size = max(1, page_size)

        result = repo.list(
            author=author,
            genre=genre,
            year=year,
            title_contains=title_contains,
            page=page,
            page_size=page_size,
        )
        # Pydantic will coerce dicts -> BookOut
        return BooksPage(**result)

    @mcp.tool
    def get_book_by_id(id: str) -> BookOut:
        """Fetch a single book by its synthetic ID (1-based row index)."""
        data = repo.get_by_id(id)
        if not data:
            raise ValueError(f"Book with ID={id} not found")
        return BookOut(**data)

    # -------- Resources (discoverable) --------

    @mcp.resource("books://dataset")
    def books_dataset() -> list[dict]:
        """Snapshot of books (capped to avoid huge payloads). Prefer list_books for paging."""
        res = repo.list(page=1, page_size=max_list_limit)
        # Return plain dicts to keep resource payloads simple/serializable
        return [BookOut(**it).model_dump() for it in res["items"]]

    @mcp.resource("books://book?id={id}")
    def book_resource(id: str) -> dict:
        """Return a single book by ID. Usage: books://book?id=123"""
        data = repo.get_by_id(id)
        if not data:
            raise ValueError(f"Book with ID={id} not found")
        return BookOut(**data).model_dump()
