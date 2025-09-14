import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv(override=True)

@dataclass(frozen=True)
class Settings:
    books_csv_path: str = os.getenv("BOOKS_CSV_PATH", "data/BooksDatasetClean.csv")
    exchange_rates_path: str = os.getenv("EXCHANGE_RATES_PATH", "data/ExchangeRates.csv")
    max_list_limit: int = int(os.getenv("MAX_LIST_LIMIT", "1000"))
    api_key: str | None = os.getenv("API_KEY") or None

settings = Settings()
