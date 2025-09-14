from fastmcp import FastMCP
from src.config import settings
from src.repos.books_repo import BooksRepository
from src.repos.exchange_repo import Rates
from src.tools.books import register_books
from src.tools.exchange import register_fx

mcp = FastMCP(
    "books-exchange",
    instructions=(
        "MCP server exposing a Books dataset (CSV via pandas) and Currency Exchange (pairwise CSV).\n"
        "Resources:\n"
        "  - books://dataset                         (snapshot, capped)\n"
        "  - books://book?id=<ID>                    (single book)\n"
        "  - fx://rates                              (supported ISO codes)\n"
        "  - fx://exchange?from=USD&to=EUR&amount=100\n"
        "Tools:\n"
        "  - list_books(...), get_book_by_id(id)\n"
        "  - convert_currency(from_ccy,to_ccy,amount), list_currencies()\n"
    ),
)

# Repositories (data sources)
books_repo = BooksRepository(settings.books_csv_path)
rates = Rates.load_csv(settings.exchange_rates_path, infer_reverse=True)

# Register tools/resources
register_books(mcp, books_repo, max_list_limit=settings.max_list_limit)
register_fx(mcp, rates)

if __name__ == "__main__":
    # Run over stdio for MCP-native clients
    mcp.run()
