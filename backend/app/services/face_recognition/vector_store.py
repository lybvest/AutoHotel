"""pgvector ???? ?? ??????? PostgreSQL ???????"""
import json
import numpy as np
from typing import Optional, List, Tuple
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.core.config import settings
from app.models.models import Guest, HAS_PGVECTOR


class VectorStore:
    """pgvector ???????"""

    def __init__(self):
        self._available = HAS_PGVECTOR and not settings.DATABASE_IS_SQLITE

    @property
    def is_available(self) -> bool:
        return self._available

    async def store_embedding(self, db: AsyncSession, guest_id: str,
                              embedding: np.ndarray) -> bool:
        """????????? PostgreSQL pgvector ?"""
        if not self._available:
            return False
        try:
            result = await db.execute(select(Guest).where(Guest.id == guest_id))
            guest = result.scalar_one_or_none()
            if guest is None:
                return False
            guest.face_embedding = embedding.tolist()
            await db.commit()
            logger.info(f"pgvector: stored embedding for guest {guest_id}")
            return True
        except Exception as e:
            logger.warning(f"pgvector store failed: {e}")
            await db.rollback()
            return False

    async def search_similar(
        self, db: AsyncSession, query_embedding: np.ndarray,
        top_k: int = 5, threshold: float = 0.50
    ) -> List[Tuple[str, str, float]]:
        """?? pgvector ?????????????

        Returns: List of (guest_id, guest_name, similarity_score)
        """
        if not self._available:
            return []

        try:
            embedding_list = query_embedding.tolist()
            embedding_str = f"[{','.join(str(x) for x in embedding_list)}]"

            stmt = text(f"""
                SELECT id, name, 1 - (face_embedding <=> :embedding::vector) AS similarity
                FROM guests
                WHERE face_embedding IS NOT NULL
                  AND 1 - (face_embedding <=> :embedding::vector) >= :threshold
                ORDER BY face_embedding <=> :embedding::vector
                LIMIT :limit
            """)

            result = await db.execute(stmt, {
                "embedding": embedding_str,
                "threshold": threshold,
                "limit": top_k
            })
            rows = result.fetchall()
            return [(row[0], row[1], row[2]) for row in rows]
        except Exception as e:
            logger.warning(f"pgvector search failed: {e}")
            return []

    async def create_index(self, db: AsyncSession) -> bool:
        """???????????"""
        if not self._available:
            return False
        try:
            nlist = 100
            dim = settings.VECTOR_DIM
            await db.execute(text(
                f"CREATE INDEX IF NOT EXISTS idx_guest_face_embedding "
                f"ON guests USING ivfflat (face_embedding vector_cosine_ops) "
                f"WITH (lists = {nlist})"
            ))
            await db.commit()
            logger.info(f"pgvector: created IVFFlat index (dim={dim}, lists={nlist})")
            return True
        except Exception as e:
            logger.warning(f"pgvector index creation failed: {e}")
            await db.rollback()
            return False

    async def load_all_embeddings(self, db: AsyncSession) -> dict:
        """?????????????????

        Returns: {guest_id: np.ndarray}
        """
        if not self._available:
            return {}
        try:
            result = await db.execute(
                select(Guest.id, Guest.face_embedding)
                .where(Guest.face_embedding.isnot(None))
            )
            rows = result.fetchall()
            embeddings = {}
            for row in rows:
                if row[1] is not None:
                    embeddings[row[0]] = np.array(row[1])
            return embeddings
        except Exception as e:
            logger.warning(f"pgvector load failed: {e}")
            return {}


# ????????
vector_store = VectorStore()
