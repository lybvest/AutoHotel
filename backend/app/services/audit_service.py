"""操作审计日志服务"""
import json
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import AuditLog

async def log_action(db: AsyncSession, operator: str, action: str,
                     entity_type: str = "", entity_id: str = "", detail: dict | None = None):
    """记录操作日志"""
    log = AuditLog(
        operator=operator, action=action,
        entity_type=entity_type, entity_id=entity_id,
        detail=json.dumps(detail, ensure_ascii=False, default=str) if detail else ""
    )
    db.add(log)
    await db.flush()

async def get_logs(db: AsyncSession, action: str | None = None, limit: int = 100):
    q = select(AuditLog)
    if action:
        q = q.where(AuditLog.action == action)
    q = q.order_by(AuditLog.created_at.desc()).limit(limit)
    result = await db.execute(q)
    return result.scalars().all()
