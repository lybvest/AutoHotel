"""监控相关 API"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.services.surveillance_service import (
    get_guest_trajectory, get_stranger_logs, get_all_trajectories,
    get_camera_status, CAMERAS, CurfewManager
)

router = APIRouter(prefix="/api/surveillance", tags=["监控管理"])

@router.get("/cameras")
async def list_cameras():
    """获取摄像头列表及状态"""
    return await get_camera_status()

@router.get("/trajectory/{guest_id}")
async def guest_trajectory(guest_id: str, limit: int = Query(100), db: AsyncSession = Depends(get_db)):
    logs = await get_guest_trajectory(db, guest_id, limit)
    return [{
        "id": log.id, "camera_id": log.camera_id,
        "camera_location": log.camera_location,
        "event_type": log.event_type, "direction": log.direction,
        "confidence": log.confidence, "snapshot_path": log.snapshot_path,
        "timestamp": log.timestamp.isoformat()
    } for log in logs]

@router.get("/trajectories")
async def all_trajectories(limit: int = Query(200), db: AsyncSession = Depends(get_db)):
    """获取所有轨迹（实时监控大屏用）"""
    logs = await get_all_trajectories(db, limit)
    return [{
        "id": log.id, "camera_id": log.camera_id,
        "camera_location": log.camera_location,
        "event_type": log.event_type, "direction": log.direction or "pass",
        "confidence": log.confidence, "snapshot_path": log.snapshot_path,
        "timestamp": log.timestamp.isoformat(),
        "guest_id": log.guest_id
    } for log in logs]

@router.get("/strangers")
async def stranger_logs(limit: int = Query(50), db: AsyncSession = Depends(get_db)):
    """获取陌生人记录"""
    logs = await get_stranger_logs(db, limit)
    return [{
        "id": log.id,
        "stranger_label": log.stranger_label,
        "camera_id": log.camera_id,
        "camera_location": log.camera_location,
        "first_seen": log.first_seen.isoformat(),
        "last_seen": log.last_seen.isoformat(),
        "snapshot_path": log.snapshot_path,
        "is_handled": log.is_handled
    } for log in logs]



# ?? ???? API ??

@router.get("/analysis/guest-status/{guest_id}")
async def guest_status(guest_id: str, db: AsyncSession = Depends(get_db)):
    """???????????/??/?????"""
    from app.services.trajectory_service import get_guest_current_status
    return await get_guest_current_status(db, guest_id)

@router.post("/analysis/run")
async def run_analysis(db: AsyncSession = Depends(get_db)):
    """????????"""
    from app.services.trajectory_service import run_trajectory_analysis
    await run_trajectory_analysis(db)
    return {"status": "ok", "message": "???????"}

@router.get("/analysis/curfew")
async def curfew_info():
    """??????"""
    from app.services.trajectory_service import is_curfew, CURFEW_START, CURFEW_END
    return {
        "is_curfew": is_curfew(),
        "curfew_start": CURFEW_START,
        "curfew_end": CURFEW_END,
        "sensitive_zones": ["3?", "4?", "5?", "??"],
        "public_zones": ["??", "???"]
    }

@router.get("/curfew/status")
async def curfew_status():
    """获取宵禁状态"""
    from app.services.surveillance_service import CurfewManager
    return {
        "is_curfew": CurfewManager.is_curfew(),
        "curfew_start": CurfewManager.CURFEW_START,
        "curfew_end": CurfewManager.CURFEW_END
    }
