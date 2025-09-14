from pathlib import Path
from src.repos.books_repo import BooksRepository

FIXTURE = Path(__file__).parent / "fixtures" / "books_small.csv"

def test_repo_load_and_split():
    repo = BooksRepository(str(FIXTURE))
    
    assert repo.count() == 5
    b1 = repo.get_by_id("2")  # synthetic ID (row-index 1-based)
    assert b1["Title"] == "The Missing Person"
    assert b1["Authors"] == ["Doris Grumbach"]
    assert b1["Category"] == ["Fiction", "General"]

def test_filters_author_genre_year_title():
    repo = BooksRepository(str(FIXTURE))

    page = repo.list(author="Colton", page=1, page_size=10)
    titles = [it["Title"] for it in page["items"]]
    assert titles == ["Goat Brothers"]

def test_pagination():
    repo = BooksRepository(str(FIXTURE))
    
    p1 = repo.list(page=1, page_size=2)
    p2 = repo.list(page=2, page_size=2)
    assert p1["page"] == 1 and p2["page"] == 2
    assert len(p1["items"]) == 2 and len(p2["items"]) == 2
    assert p1["total"] == 5
