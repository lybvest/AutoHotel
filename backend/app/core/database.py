"""??????? ?? ?? SQLite(??) ? PostgreSQL + pgvector(??)"""
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import event, text
from app.core.config import settings
import logging

logger = logging.getLogger("autohotel")

DATABASE_URL = settings.DATABASE_URL

# ?????????
_is_sqlite = "sqlite" in DATABASE_URL
settings.DATABASE_IS_SQLITE = _is_sqlite

if _is_sqlite:
    engine = create_async_engine(DATABASE_URL, echo=settings.DEBUG)
else:
    engine = create_async_engine(
        DATABASE_URL,
        echo=settings.DEBUG,
        pool_size=20,
        max_overflow=10,
        pool_pre_ping=True,
    )

async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    async with async_session() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db():
    """?????????? + ?? pgvector ??"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # ? PostgreSQL ?? pgvector ?????????
    if not _is_sqlite:
        try:
            async with engine.begin() as conn:
                await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                logger.info("pgvector extension registered")
        except Exception as e:
            logger.warning(f"pgvector extension registration failed: {e}")

    logger.info(f"Database initialized: {'SQLite' if _is_sqlite else 'PostgreSQL'}")
