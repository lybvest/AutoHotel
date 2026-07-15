# ──── 后端 Dockerfile ────
FROM python:3.12-slim

WORKDIR /app

# 系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 默认用 SQLite，生产通过环境变量覆盖
ENV DATABASE_URL=sqlite+aiosqlite:///data/autohotel.db
ENV PYTHONUNBUFFERED=1

RUN mkdir -p /app/data

EXPOSE 8000

CMD ["sh", "-c", "python seed.py && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
