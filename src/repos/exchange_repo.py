from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Tuple, Set, Any
import pandas as pd


@dataclass
class Rates:
    """
    Pandas-backed, CSV-only exchange rates.

    CSV format (case-insensitive headers):
        from,to,rate
        USD,EUR,0.92000000
        EUR,USD,1.08695652
        ...

    Semantics:
      amount * rate converts FROM -> TO
    """
    # internal store for fast lookups
    _pairs: Dict[Tuple[str, str], float]
    infer_reverse: bool = True  # if missing A->B, try 1/(B->A)

    # ---------- Loading ----------
    @classmethod
    def load_csv(cls, path: str, *, infer_reverse: bool = True) -> "Rates":
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"Exchange CSV not found at {path}")

        # Read and normalize headers
        df = pd.read_csv(p, dtype="string", keep_default_na=True, na_filter=True, encoding="utf-8")
        if df.empty or df.columns.size == 0:
            raise ValueError("CSV appears empty or missing header")

        colmap = {c.strip().lower(): c for c in df.columns}
        for need in ("from", "to", "rate"):
            if need not in colmap:
                raise ValueError("CSV header must include: from,to,rate")

        df = df.rename(columns={
            colmap["from"]: "from",
            colmap["to"]: "to",
            colmap["rate"]: "rate",
        })

        # Normalize values
        df["from"] = df["from"].astype("string").str.strip().str.upper()
        df["to"]   = df["to"].astype("string").str.strip().str.upper()
        df["rate"] = pd.to_numeric(df["rate"], errors="coerce")

        # Validate + clean
        df = df.dropna(subset=["from", "to", "rate"])
        df = df[df["from"] != df["to"]]
        df = df[df["rate"] > 0]

        if df.empty:
            raise ValueError("No valid rows found in CSV (after cleaning)")

        # Deduplicate pairs: keep the last occurrence
        df = df.drop_duplicates(subset=["from", "to"], keep="last")

        pairs = {(frm, to): float(rate) for frm, to, rate in df[["from", "to", "rate"]].itertuples(index=False, name=None)}
        return cls(_pairs=pairs, infer_reverse=infer_reverse)

    # ---------- Queries ----------
    def list_supported(self) -> list[str]:
        codes: Set[str] = set()
        for frm, to in self._pairs.keys():
            codes.add(frm); codes.add(to)
        return sorted(codes)

    def has_pair(self, from_ccy: str, to_ccy: str) -> bool:
        frm, to = from_ccy.upper(), to_ccy.upper()
        return (frm, to) in self._pairs or (self.infer_reverse and (to, frm) in self._pairs)

    def get_rate(self, from_ccy: str, to_ccy: str) -> Tuple[float, bool]:
        """
        Returns (rate, inferred). If direct pair missing and infer_reverse=True,
        compute as the inverse of the reverse pair.
        """
        frm, to = from_ccy.upper(), to_ccy.upper()
        if frm == to:
            return 1.0, False
        direct = self._pairs.get((frm, to))
        if direct is not None:
            return direct, False
        if self.infer_reverse:
            rev = self._pairs.get((to, frm))
            if rev is not None:
                if rev == 0:
                    raise ValueError(f"Reverse pair has zero rate for {to}->{frm}")
                return 1.0 / rev, True
        raise ValueError(f"No rate for {frm}->{to}")

    def convert(self, from_ccy: str, to_ccy: str, amount: float) -> Dict[str, Any]:
        if from_ccy is None or to_ccy is None:
            raise ValueError("Missing 'from' or 'to' parameter.")
        if amount is None:
            raise ValueError("Missing 'amount' parameter.")
        try:
            amt = float(amount)
        except Exception:
            raise ValueError("Amount must be numeric.")

        rate, inferred = self.get_rate(from_ccy, to_ccy)
        converted = amt * rate
        return {
            "from": from_ccy.upper(),
            "to": to_ccy.upper(),
            "amount": amt,
            "rate": rate,
            "converted": converted,
            "inferred": inferred,
        }
