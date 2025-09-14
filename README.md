# MCP Server — Books + Currency Exchange

An MCP (Model Context Protocol) server built with **FastMCP 2** that serves:

- **Books dataset (CSV via pandas)** with listing, filtering, pagination, and fetch-by-ID.
- **Currency exchange (pairwise CSV via pandas)** with `/exchange?from=…&to=…&amount=…` semantics.

---

## Setup instructions

### Requirements
- Python **3.10+**
- Recommended: a virtual environment

### 1) Install dependencies
```bash
pip install -r requirements.txt
```

### 2) Place datasets
- **Books CSV** at: `data/BooksDatasetClean.csv`  
  Required headers (exact):  
  `Title, Authors, Description, Category, Publisher, Price Starting With ($), Publish Date (Month), Publish Date (Year)`
- **Exchange pairs CSV** at: `data/exchange_pairs.csv`  
  Required headers (case-insensitive): `from,to,rate`  
  Semantics: **amount × rate = converted** (ordered pair FROM → TO).

### 3) Configure (optional)
Set environment variables (defaults shown):
```bash
export BOOKS_CSV_PATH=data/BooksDatasetClean.csv
export EXCHANGE_RATES_PATH=data/exchange_pairs.csv
export MAX_LIST_LIMIT=1000
```

### 4) Run the server

**A) MCP stdio (native)**
```bash
python server.py
```

**B) HTTP (easy testing)**
```bash
uvicorn server:http_app --host 127.0.0.1 --port 8000
# MCP JSON-RPC endpoint: http://127.0.0.1:8000/mcp
```

**C) Docker**
```bash
docker build -t mcp-books-exchange .
docker run --rm -p 8000:8000 \
  -v "$PWD/data:/app/data" \
  -e BOOKS_CSV_PATH=/app/data/BooksDatasetClean.csv \
  -e EXCHANGE_RATES_PATH=/app/data/exchange_pairs.csv \
  mcp-books-exchange
```

---

## Example requests & responses

You can interact via the **FastMCP Python client** or by POSTing **JSON-RPC** to `/mcp`.

### Using the FastMCP client (HTTP)
```python
from fastmcp import Client
import asyncio

async def demo():
    async with Client("http://127.0.0.1:8000/mcp") as c:
        # 1) List books (filters + pagination)
        page = await c.call_tool("list_books", {
            "genre": "Programming",
            "title_contains": "code",
            "page": 1,
            "page_size": 5
        })
        print(page.data)  # -> {"page":1,"page_size":5,"total":1,"items":[{...}]}

        # 2) Fetch by ID
        b = await c.call_tool("get_book_by_id", {"id": "1"})
        print(b.data)     # -> {"ID":"1","Title":"...","Authors":[...], ...}

        # 3) Exchange as a resource
        fx = await c.read_resource("fx://exchange?from=USD&to=EUR&amount=100")
        print(fx.data)    # -> {"from":"USD","to":"EUR","amount":100.0,"rate":0.92,"converted":92.0,"inferred":false}

asyncio.run(demo())
```

### Resource URIs (discoverable)
- `books://dataset` → snapshot (capped by `MAX_LIST_LIMIT`)
- `books://book?id=<ID>` → single book
- `fx://rates` → supported ISO codes
- `fx://exchange?from=USD&to=EUR&amount=100` → converted value

### Raw JSON-RPC (HTTP)
POST to `http://127.0.0.1:8000/mcp` with `Content-Type: application/json`.

**Call a tool (`list_books`)**
```json
{
  "jsonrpc": "2.0",
  "id": "1",
  "method": "tools/call",
  "params": {
    "name": "list_books",
    "arguments": {
      "author": "Gaiman",
      "page": 1,
      "page_size": 10
    }
  }
}
```
**Response (truncated)**
```json
{
  "jsonrpc": "2.0",
  "id": "1",
  "result": {
    "data": {
      "page": 1,
      "page_size": 10,
      "total": 1,
      "items": [
        {
          "ID": "2",
          "Title": "Good Omens",
          "Authors": ["Neil Gaiman", "Terry Pratchett"],
          "Category": ["Fantasy", "Comedy"],
          "Publisher": "Gollancz",
          "Price": 12.5,
          "PubMonth": 5,
          "PubYear": 1990
        }
      ]
    }
  }
}
```

**Read a resource (`fx://exchange`)**
```json
{
  "jsonrpc": "2.0",
  "id": "2",
  "method": "resources/read",
  "params": { "uri": "fx://exchange?from=USD&to=EUR&amount=100" }
}
```
**Response**
```json
{
  "jsonrpc": "2.0",
  "id": "2",
  "result": {
    "data": {
      "from": "USD",
      "to": "EUR",
      "amount": 100.0,
      "rate": 0.92,
      "converted": 92.0,
      "inferred": false
    }
  }
}
```

---

## What the server does

### Books (pandas)
- Loads `BooksDatasetClean.csv` with columns:
  - `Title, Authors, Description, Category, Publisher, Price Starting With ($), Publish Date (Month), Publish Date (Year)`
- Normalization:
  - **Authors**: supports strings like  
    `"By Aksyonov, Vassily, Heim, Michael Henry, and Bouis, Antonina W."`  
    Parsed to `["Vassily Aksyonov", "Michael Henry Heim", "Antonina W. Bouis"]`.
  - **Category**: comma-split → list (e.g., `"Fantasy,Adventure"` → `["Fantasy","Adventure"]`).
  - **Price**: parsed to numeric (nullable).
  - **PubMonth / PubYear**: nullable integers.
  - **ID**: synthetic 1-based row index (string).
- Tools:
  - `list_books(author?, genre?, year?, title_contains?, page=1, page_size=50)`
    - `author` matches within any parsed author (case-insensitive substring).
    - `genre` matches within any category token (case-insensitive substring).
    - `year` exact match on publish year.
    - `title_contains` substring match on Title.
  - `get_book_by_id(id)`
- Resources:
  - `books://dataset` (capped by `MAX_LIST_LIMIT`)
  - `books://book?id=<ID>`

### Exchange (pandas, pairwise CSV only)
- Loads `from,to,rate`; deduplicates by `(from,to)`; ignores invalid rows.
- **Semantics**: `converted = amount * rate` for `FROM → TO`.
- If a direct pair is missing and `infer_reverse=True`, uses the inverse of `TO → FROM`.
- Tools:
  - `convert_currency(from_ccy, to_ccy, amount)`
  - `list_currencies()`
- Resources:
  - `fx://rates`
  - `fx://exchange?from={from_ccy}&to={to_ccy}&amount={amount}`

---

## Design choices and tradeoffs

### MCP shape: **Resources vs Tools**
- **Resources** provide discoverability (`books://…`, `fx://…`) and simple “bookmarkable” reads.
- **Tools** handle parameterized queries and **pagination**; nicer UX for filtering.

**Tradeoff:** resources can get heavy (large payloads). We cap `books://dataset` via `MAX_LIST_LIMIT` and recommend `list_books`.

### Data layer: **pandas**
- Chosen for robust CSV handling, type coercion, and fast filtering.
- Authors parsing supports complex “Surname, Given” sequences with `and/&` and optional `By` prefix.

**Tradeoff:** pandas loads the CSV in-memory—great for this assignment scale; for very large datasets, you’d stream or use a DB.

### Book IDs
- Synthetic **1-based row index** for simplicity and stability (given a fixed CSV order).  
**Tradeoff:** if the file is re-ordered, IDs shift. For stronger stability, derive IDs from a hash of key fields.

### Exchange rates: **pairwise CSV**
- You requested **no base**, so we store **ordered pairs** (`from,to,rate`) and optionally infer missing reverse pairs by inversion.

**Tradeoff:** maintaining both directions doubles rows; inversion avoids duplication but assumes reciprocity (sane for synthetic/static tables).

### Matching strategy
- `author` / `genre` use **substring** matches (case-insensitive) across token lists for flexibility.  
**Tradeoff:** substring can over-match (“Ann” matches “Annette”). You can switch to exact token matching if needed.

### Error handling
- Clear `ValueError` messages for:
  - Missing parameters, unknown IDs/codes, non-numeric amounts.
  - Malformed CSV rows (invalid rate, missing headers).

### Transport
- **stdio** for MCP-native clients; **HTTP** via Uvicorn for easy local testing/integration.

---

## Tests (optional)

```bash
pytest -q
```

**Reminder: add dataset fixtures under `tests/fixtures/` before running tests.**

- `tests/fixtures/books_small.csv` → **first 5 rows** of your `BooksDatasetClean.csv` **with the original headers**:  
  `Title, Authors, Description, Category, Publisher, Price Starting With ($), Publish Date (Month), Publish Date (Year)`
- `tests/fixtures/exchange_pairs_small.csv` → a small subset of your FX pairs with headers:  
  ```
  from,to,rate
  USD,EUR,0.92
  EUR,USD,1.08695652
  ...
  ```

**Covers:**
- Books repo parsing & filters  
- Exchange conversion & reverse inference  
- End-to-end MCP over HTTP via the FastMCP client
