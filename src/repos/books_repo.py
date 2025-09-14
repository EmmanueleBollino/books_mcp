import re
import pandas as pd
from typing import List, Dict, Any, Optional
from pathlib import Path

CANON = {
    "Title": "Title",
    "Authors": "Authors",
    "Description": "Description",
    "Category": "Category",
    "Publisher": "Publisher",
    "Price Starting With ($)": "Price",
    "Publish Date (Month)": "PubMonth",
    "Publish Date (Year)": "PubYear",
}

def _split_list_field(value) -> List[str]:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    return [p.strip() for p in str(value).split(",") if p.strip()]

def _parse_authors(value) -> List[str]:
    """Parse 'By Surname, Given, Surname, Given, and Surname, Given' into ['Given Surname', ...]."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    s = str(value).strip()

    # Remove 'By ' prefix (case-insensitive)
    s = re.sub(r"^\s*by\s+", "", s, flags=re.IGNORECASE)

    # Normalize separators: turn ' and ' / ' & ' (optionally with leading comma) into ', '
    s = re.sub(r"\s*,?\s+(and|&)\s+", ", ", s, flags=re.IGNORECASE)

    # Now extract all pairs 'Surname, Given Names'
    # This looks for segments like: <no-comma text> , <no-comma-but-can-have-spaces-and-dots>
    pairs = re.findall(r"([^,]+)\s*,\s*([^,]+)", s)

    authors: List[str] = []
    if pairs:
        for surname, given in pairs:
            surname = surname.strip()
            given = given.strip()
            if surname and given:
                authors.append(f"{given} {surname}")
    else:
        # Fallback: simple comma split (handles datasets that already store 'First Last, Second Last')
        toks = [t.strip() for t in s.split(",") if t.strip() and t.lower() not in ("by", "and")]
        # If it looks like alternating tokens (Surname/Given), try to pair them anyway
        if len(toks) % 2 == 0:
            for i in range(0, len(toks), 2):
                authors.append(f"{toks[i+1]} {toks[i]}")
        else:
            # Give up pairing; return tokens as-is
            authors = toks

    return authors

class BooksRepository:
    def __init__(self, csv_path: str):
        p = Path(csv_path)
        if not p.exists():
            raise FileNotFoundError(f"Books CSV not found at {csv_path}")

        df_raw = pd.read_csv(
            p, dtype="string", keep_default_na=True, na_filter=True, encoding="utf-8"
        )
        missing = [c for c in CANON if c not in df_raw.columns]
        if missing:
            raise ValueError(f"Missing required columns in CSV: {missing}")

        df = df_raw.rename(columns=CANON).copy()

        # Normalize base text columns
        for col in ("Title", "Description", "Publisher"):
            df[col] = df[col].astype("string").fillna("").str.strip()

        # Price -> Float64
        df["Price"] = df["Price"].astype("Float64")

        # Year/Month as nullable ints
        df["PubYear"] = pd.to_numeric(df["PubYear"], errors="coerce").astype("Int64")
        df["PubMonth"] = pd.to_numeric(df["PubMonth"], errors="coerce").astype("Int64")

        # Synthetic 1-based ID (string)
        df.insert(0, "ID", (df.reset_index().index + 1).astype("Int64").astype("string"))

        # Precompute parsed lists for fast filtering/output
        df["AuthorsList"] = df["Authors"].apply(_parse_authors)
        df["CategoryList"] = df["Category"].apply(_split_list_field)

        self.df = df

    def count(self) -> int:
        return int(len(self.df))

    def get_by_id(self, book_id: str) -> Optional[Dict[str, Any]]:
        mask = self.df["ID"] == str(book_id)
        if not mask.any():
            return None
        row = self.df.loc[mask].iloc[0]
        return self._row_to_dict(row)

    def list(
        self,
        *,
        page: int = 1,
        page_size: int = 50,
        author: Optional[str] = None,          # matches inside any parsed author
        genre: Optional[str] = None,           # matches inside any parsed category
        year: Optional[int] = None,
        title_contains: Optional[str] = None,
    ) -> Dict[str, Any]:
        df = self.df

        if author:
            needle = author.lower()
            df = df[df["AuthorsList"].apply(lambda lst: any(needle in a.lower() for a in lst))]
        if genre:
            needle = genre.lower()
            df = df[df["CategoryList"].apply(lambda lst: any(needle in g.lower() for g in lst))]
        if year not in (None, ""):
            df = df[df["PubYear"] == int(year)]
        if title_contains:
            df = df[df["Title"].str.contains(title_contains, case=False, na=False)]

        total = int(len(df))
        page = max(1, int(page))
        page_size = max(1, min(int(page_size), 200))

        start = (page - 1) * page_size
        end = start + page_size
        page_df = df.iloc[start:end]

        items = [self._row_to_dict(r) for _, r in page_df.iterrows()]
        return {"page": page, "page_size": page_size, "total": total, "items": items}

    @staticmethod
    def _row_to_dict(row: pd.Series) -> Dict[str, Any]:
        return {
            "ID": str(row.get("ID")) if pd.notna(row.get("ID")) else "",
            "Title": str(row.get("Title")) if pd.notna(row.get("Title")) else "",
            "Authors": list(row.get("AuthorsList") or []),      # ← list[str], normalized
            "Description": str(row.get("Description")) if pd.notna(row.get("Description")) else "",
            "Category": list(row.get("CategoryList") or []),    # ← list[str]
            "Publisher": str(row.get("Publisher")) if pd.notna(row.get("Publisher")) else "",
            "Price": float(row.get("Price")) if pd.notna(row.get("Price")) else None,
            "PubMonth": int(row.get("PubMonth")) if pd.notna(row.get("PubMonth")) else None,
            "PubYear": int(row.get("PubYear")) if pd.notna(row.get("PubYear")) else None,
        }
