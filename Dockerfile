# syntax=docker/dockerfile:1
FROM python:3.12-slim

# System safety + speed
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# (Optional but helpful for some numpy/pandas wheels)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps first (better build cache)
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy source
COPY server.py ./server.py
COPY src ./src

# Create a data directory (mount your CSVs here at runtime)
RUN mkdir -p /app/data
# Default paths (can be overridden at `docker run` with -e)
ENV BOOKS_CSV_PATH=/app/data/BooksDatasetClean.csv
ENV EXCHANGE_RATES_PATH=/app/data/exchange_pairs.csv
ENV MAX_LIST_LIMIT=1000

EXPOSE 8000

# Serve MCP over HTTP at /mcp (good for local testing and clients)
CMD ["uvicorn", "server:http_app", "--host", "0.0.0.0", "--port", "8000"]
