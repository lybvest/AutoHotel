"""监控与人脸追踪服务"""
import asyncio
import json
from loguru import logger
from datetime import datetime
from typing import Optional, Dict, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.models import (
    AccessLog, StrangerLog, Alert, AlertType, AlertSeverity,
    Guest, Booking, BookingStatus
)

CAMERAS = [
    {"id": "CAM-001", "location": "大厅", "rtsp": "", "status": "offline"},
    {"id": "CAM-002", "location": "酒店外左侧", "rtsp": "", "status": "offline"},
    {"id": "CAM-003", "location": "酒店外右侧", "rtsp": "", "status": "offline"},
    {"id": "CAM-301", "location": "3楼走廊东", "rtsp": "", "status": "offline"},
    {"id": "CAM-302", "location": "3楼走廊西", "rtsp": "", "status": "offline"},
    {"id": "CAM-401", "location": "4楼走廊东", "rtsp": "", "status": "offline"},
    {"id": "CAM-402", "location": "4楼走廊西", "rtsp": "", "status": "offline"},
    {"id": "CAM-501", "location": "5楼走廊东", "rtsp": "", "status": "offline"},
    {"id": "CAM-502", "location": "5楼走廊西", "rtsp": "", "status": "offline"},
]

class CurfewManager:
    CURFEW_START = 0
    CURFEW_END = 6

    @classmethod
    def is_curfew(cls) -> bool:
        now = datetime.now()
        hour = now.hour
        return hour >= cls.CURFEW_START and hour < cls.CURFEW_END

    @classmethod
    async def check_access(cls, db: AsyncSession, guest_id: Optional[str], camera_location: str) -> dict:
        if not cls.is_curfew():
            return {"allowed": True, "reason": "非宵禁时段"}
        if guest_id:
            result = await db.execute(
                select(Booking).where(Booking.guest_id == guest_id, Booking.status == BookingStatus.CHECKED_IN)
            )
            if result.scalar():
                return {"allowed": True, "reason": "住客"}
            return {"allowed": False, "reason": "非在住客人，宵禁时段禁止入内"}
        if "外" in camera_location:
            return {"allowed": False, "reason": "宵禁时段，未登记人员禁止入内"}
        return {"allowed": True, "reason": "内部区域"}


async def get_guest_trajectory(db: AsyncSession, guest_id: str, limit: int = 100):
    result = await db.execute(
        select(AccessLog).where(AccessLog.guest_id == guest_id).order_by(AccessLog.timestamp.desc()).limit(limit)
    )
    return result.scalars().all()


async def get_stranger_logs(db: AsyncSession, limit: int = 50):
    result = await db.execute(
        select(StrangerLog).order_by(StrangerLog.first_seen.desc()).limit(limit)
    )
    return result.scalars().all()


async def get_all_trajectories(db: AsyncSession, limit: int = 200):
    result = await db.execute(
        select(AccessLog).order_by(AccessLog.timestamp.desc()).limit(limit)
    )
    return result.scalars().all()


async def get_camera_status() -> List[dict]:
    try:
        from app.services.face_recognition import face_engine
        stats = face_engine.get_stats()
        for cam in CAMERAS:
            cam["status"] = "online" if stats.get("initialized") else "offline"
            cam["face_engine"] = stats
    except Exception:
        pass
    return CAMERAS


class FaceRecognitionService:
    def __init__(self):
        self.running = False

    async def start(self, db: AsyncSession):
        self.running = True
        logger.info("人脸识别服务状态: 已启用 (由 FaceWorker 进程处理)")

    async def stop(self):
        self.running = False


face_service = FaceRecognitionService()


async def check_worker_health(db: AsyncSession):
    from datetime import datetime, timezone, timedelta
    from app.models.models import Alert, AlertType, AlertSeverity
    try:
        from app.api.face_recognition import _worker_status
        if not _worker_status.get("online"):
            return
        last_heartbeat = _worker_status.get("last_heartbeat")
        if not last_heartbeat:
            return
        now = datetime.now(timezone(timedelta(hours=8)))
        last = datetime.fromisoformat(last_heartbeat)
        seconds_since = (now - last).total_seconds()
        if seconds_since > 30:
            alert = Alert(
                alert_type=AlertType.CAMERA_OFFLINE,
                severity=AlertSeverity.WARNING,
                title="FaceWorker 心跳超时",
                message=f"Worker 最后心跳: {last.strftime('%H:%M:%S')}，已超时 {seconds_since:.0f} 秒"
            )
            db.add(alert)
            await db.commit()
            from app.services.notification_service import notify_alert
            await notify_alert("warning", "FaceWorker 心跳超时",
                              f"最后心跳: {last.strftime('%H:%M:%S')}，已超时 {seconds_since:.0f} 秒")
    except Exception:
        pass


async def check_camera_health(db: AsyncSession):
    from datetime import datetime, timezone, timedelta
    from app.models.models import Alert, AlertType, AlertSeverity
    try:
        from app.api.face_recognition import _worker_status
        stats = _worker_status.get("stats", {})
        cameras = stats.get("cameras", [])
        for cam in cameras:
            if not cam.get("running"):
                alert = Alert(
                    alert_type=AlertType.CAMERA_OFFLINE,
                    severity=AlertSeverity.WARNING,
                    title=f"摄像头离线: {cam.get('id', 'Unknown')}",
                    message=f"位置: {cam.get('location', 'Unknown')} 摄像头离线"
                )
                db.add(alert)
        await db.commit()
    except Exception:
        pass
