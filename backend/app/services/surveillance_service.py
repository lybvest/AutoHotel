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

# ── 摄像头配置 ──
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

# ── 宵禁检查 ──

class CurfewManager:
    """宵禁管理器"""
    CURFEW_START = 0   # 凌晨0点
    CURFEW_END = 6     # 早上6点

    @classmethod
    def is_curfew(cls) -> bool:
        """当前是否在宵禁时段"""
        now = datetime.now()
        hour = now.hour
        return hour >= cls.CURFEW_START and hour < cls.CURFEW_END

    @classmethod
    async def check_access(cls, db: AsyncSession, guest_id: Optional[str],
                           camera_location: str) -> dict:
        """
        检查某人是否有权限进入
        返回: {"allowed": bool, "reason": str}
        """
        if not cls.is_curfew():
            return {"allowed": True, "reason": "非宵禁时段"}

        # 宵禁时段
        if guest_id:
            # 检查是否有活跃入住
            result = await db.execute(
                select(Booking).where(
                    Booking.guest_id == guest_id,
                    Booking.status == BookingStatus.CHECKED_IN
                )
            )
            if result.scalar():
                return {"allowed": True, "reason": "住客"}

            return {"allowed": False, "reason": "非在住客人，宵禁时段禁止入内"}

        # 无身份
        if "外" in camera_location:
            return {"allowed": False, "reason": "宵禁时段，未登记人员禁止入内"}

        return {"allowed": True, "reason": "内部区域"}


# ── 轨迹查询 ──

async def get_guest_trajectory(db: AsyncSession, guest_id: str, limit: int = 100):
    """查询客人轨迹"""
    result = await db.execute(
        select(AccessLog).where(AccessLog.guest_id == guest_id)
        .order_by(AccessLog.timestamp.desc()).limit(limit)
    )
    return result.scalars().all()


async def get_stranger_logs(db: AsyncSession, limit: int = 50):
    """查询陌生人记录"""
    result = await db.execute(
        select(StrangerLog).order_by(StrangerLog.first_seen.desc()).limit(limit)
    )
    return result.scalars().all()


async def get_all_trajectories(db: AsyncSession, limit: int = 200):
    """获取所有轨迹（用于实时监控大屏）"""
    result = await db.execute(
        select(AccessLog).order_by(AccessLog.timestamp.desc()).limit(limit)
    )
    return result.scalars().all()


async def get_camera_status() -> List[dict]:
    """获取摄像头状态（含人脸识别Worker状态）"""
    try:
        from app.services.face_recognition import face_engine
        stats = face_engine.get_stats()
        # 标记摄像头状态
        for cam in CAMERAS:
            cam["status"] = "online" if stats.get("initialized") else "offline"
            cam["face_engine"] = stats
    except Exception:
        pass
    return CAMERAS


# ── 人脸识别接口桩 ──

class FaceRecognitionService:
    """
    人脸识别服务 (已由 face_recognition 模块实现)
    此桩保留用于向后兼容和系统级操作
    """

    def __init__(self):
        self.running = False

    async def start(self, db: AsyncSession):
        self.running = True
        logger.info("人脸识别服务状态: 已启用 (由 FaceWorker 进程处理)")

    async def stop(self):
        self.running = False


face_service = FaceRecognitionService()


# ???????????????????????????????????????????????????????????????
# Worker ????
# ???????????????????????????????????????????????????????????????

async def check_worker_health(db: AsyncSession):
    """?? FaceWorker ??????"""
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
            # Worker ????
            alert = Alert(
                alert_type=AlertType.CAMERA_OFFLINE,
                severity=AlertSeverity.WARNING,
                title="FaceWorker ????",
                message=f"Worker ????: {last.strftime('%H:%M:%S')}??? {seconds_since:.0f} ?"
            )
            db.add(alert)
            await db.commit()

            # ??
            from app.services.notification_service import notify_alert
            await notify_alert("warning", "FaceWorker ????",
                              f"????: {last.strftime('%H:%M:%S')}??? {seconds_since:.0f} ?")
    except Exception:
        pass


async def check_camera_health(db: AsyncSession):
    """?????????"""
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
                    title=f"?????: {cam.get('id', 'Unknown')}",
                    message=f"??: {cam.get('location', 'Unknown')}??????"
                )
                db.add(alert)
        await db.commit()
    except Exception:
        pass
