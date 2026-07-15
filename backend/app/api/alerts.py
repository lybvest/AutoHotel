"""预警 API"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.schemas.schemas import AlertOut, APIResponse
from app.services import alert_service

router = APIRouter(prefix="/api/alerts", tags=["预警管理"])

@router.get("", response_model=list[AlertOut])
async def list_alerts(resolved: bool | None = Query(None), db: AsyncSession = Depends(get_db)):
    return await alert_service.get_alerts(db, resolved)

@router.post("/{alert_id}/resolve")
async def resolve_alert(alert_id: str, db: AsyncSession = Depends(get_db)):
    await alert_service.resolve_alert(db, alert_id)
    return APIResponse(message="预警已处理")

@router.get("/stats")
async def alert_stats(db: AsyncSession = Depends(get_db)):
    """????????"""
    from app.services.alert_engine import get_alert_stats
    return await get_alert_stats(db)
