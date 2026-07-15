"""审计日志 API"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.services import audit_service

router = APIRouter(prefix="/api/audit", tags=["审计日志"])

@router.get("/logs")
async def get_logs(action: str | None = Query(None), limit: int = Query(100), db: AsyncSession = Depends(get_db)):
    logs = await audit_service.get_logs(db, action, limit)
    return [{
        "id": l.id, "operator": l.operator, "action": l.action,
        "entity_type": l.entity_type, "entity_id": l.entity_id,
        "detail": l.detail, "created_at": l.created_at.isoformat()
    } for l in logs]

@router.get("/room/{room_id}")
async def get_room_audit_logs(room_id: str, limit: int = Query(50), db: AsyncSession = Depends(get_db)):
    """???????????????"""
    from sqlalchemy import select
    from app.models.models import AuditLog
    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.entity_type == "room", AuditLog.entity_id == room_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
    )
    logs = result.scalars().all()
    return [{
        "id": l.id, "operator": l.operator, "action": l.action,
        "entity_type": l.entity_type, "entity_id": l.entity_id,
        "detail": l.detail, "created_at": l.created_at.isoformat()
    } for l in logs]