"""SQLite -> PostgreSQL ??????

Usage:
    1. ?? PostgreSQL ???? pgvector ?????
    2. ?? DATABASE_URL ?????? PostgreSQL
    3. ??: python migrate_to_postgres.py

???: ????? + ??
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from sqlalchemy import create_engine, text, inspect
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.core.config import settings
from app.core.database import Base
from app.models.models import *  # noqa: F401


async def migrate():
    sqlite_url = f"sqlite:///{settings.BASE_DIR}/autohotel.db"
    pg_url = settings.DATABASE_URL

    if "sqlite" in pg_url:
        print("ERROR: DATABASE_URL is still pointing to SQLite. Set it to PostgreSQL first.")
        return

    # Sync engine for SQLite
    sqlite_engine = create_engine(sqlite_url)

    # Async engine for PostgreSQL
    pg_engine = create_async_engine(pg_url)
    pg_session = async_sessionmaker(pg_engine, class_=AsyncSession)

    print(f"Source: {sqlite_url}")
    print(f"Target: {pg_url}")

    # 1. Create tables in PostgreSQL
    async with pg_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # 2. Register pgvector extension
    async with pg_engine.begin() as conn:
        try:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            print("pgvector extension registered")
        except Exception as e:
            print(f"WARNING: pgvector extension failed: {e}")

    # 3. Copy data table by table
    inspector = inspect(sqlite_engine)
    table_names = inspector.get_table_names()

    async with pg_session() as session:
        for table_name in table_names:
            try:
                # Read from SQLite
                with sqlite_engine.connect() as conn:
                    result = conn.execute(text(f"SELECT * FROM {table_name}"))
                    rows = result.fetchall()
                    columns = result.keys()

                if not rows:
                    print(f"  {table_name}: 0 rows (empty)")
                    continue

                # Insert into PostgreSQL
                col_list = ", ".join(columns)
                placeholders = ", ".join([f":{c}" for c in columns])

                for row in rows:
                    row_dict = dict(zip(columns, row))
                    # Convert face_embedding if present
                    if "face_embedding" in row_dict and row_dict["face_embedding"]:
                        import json
                        try:
                            row_dict["face_embedding"] = json.loads(row_dict["face_embedding"])
                        except (json.JSONDecodeError, TypeError):
                            row_dict["face_embedding"] = None

                    stmt = text(
                        f"INSERT INTO {table_name} ({col_list}) VALUES ({placeholders}) "
                        f"ON CONFLICT DO NOTHING"
                    )
                    await session.execute(stmt, row_dict)

                await session.commit()
                print(f"  {table_name}: {len(rows)} rows migrated")
            except Exception as e:
                print(f"  {table_name}: ERROR - {e}")
                await session.rollback()

    # 4. Create pgvector index
    try:
        async with pg_session() as session:
            await session.execute(text(
                "CREATE INDEX IF NOT EXISTS idx_guest_face_embedding "
                "ON guests USING ivfflat (face_embedding vector_cosine_ops) "
                "WITH (lists = 100)"
            ))
            await session.commit()
            print("pgvector index created")
    except Exception as e:
        print(f"WARNING: pgvector index creation failed: {e}")

    print("\nMigration complete!")
    await pg_engine.dispose()


if __name__ == "__main__":
    asyncio.run(migrate())
