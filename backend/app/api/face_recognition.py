"""人脸识别 API 路由"""
import json
from loguru import logger
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.models.models import (
    Guest, AccessLog, StrangerLog, Alert, AlertType, AlertSeverity, Booking, BookingStatus
)

router = APIRouter(prefix="/api/face-recognition", tags=["人脸识别"])

# ── 请求/响应模型 ──

class FaceDetectionRequest(BaseModel):
    camera_id: str
    camera_location: str
    guest_id: Optional[str] = None
    guest_name: Optional[str] = None
    stranger_label: Optional[str] = None
    is_stranger: bool = True
    confidence: float = 0.0
    similarity: float = 0.0
    snapshot_path: str = ""
    timestamp: str = ""
    bbox: List[int] = []

class FaceRegistrationRequest(BaseModel):
    guest_id: str
    face_encoding: Optional[List[float]] = None
    face_image_path: str = ""

class FaceMatchRequest(BaseModel):
    image_base64: str
    top_k: int = 3

class FaceMatchResponse(BaseModel):
    guest_id: Optional[str] = None
    guest_name: Optional[str] = None
    similarity: float = 0.0
    is_match: bool = False


@router.post("/detection")
async def receive_detection(
    data: FaceDetectionRequest,
    db: AsyncSession = Depends(get_db)
):
    """接收来自 FaceWorker 的检测结果"""
    try:
        timestamp = datetime.fromisoformat(data.timestamp) if data.timestamp else datetime.now(timezone(timedelta(hours=8)))

        if data.is_stranger and data.stranger_label:
            stranger = StrangerLog(
                stranger_label=data.stranger_label,
                camera_id=data.camera_id,
                camera_location=data.camera_location,
                first_seen=timestamp,
                last_seen=timestamp,
                snapshot_path=data.snapshot_path
            )
            db.add(stranger)

            alert = Alert(
                alert_type=AlertType.STRANGER_DETECTED,
                severity=AlertSeverity.WARNING,
                title=f"检测到未登记人员 {data.stranger_label}",
                message=f"位置: {data.camera_location}",
                related_entity_type="stranger"
            )
            db.add(alert)
            await db.commit()

            try:
                from app.main import ws_manager
                await ws_manager.broadcast({
                    "type": "stranger_detected",
                    "data": {
                        "stranger_label": data.stranger_label,
                        "camera_location": data.camera_location,
                        "snapshot_path": data.snapshot_path,
                        "timestamp": timestamp.isoformat()
                    }
                })
            except Exception:
                pass

            return {"status": "ok", "type": "stranger", "label": data.stranger_label}

        elif data.guest_id:
            log = AccessLog(
                guest_id=data.guest_id,
                camera_id=data.camera_id,
                camera_location=data.camera_location,
                event_type="pass",
                direction="",
                confidence=data.confidence,
                snapshot_path=data.snapshot_path,
                timestamp=timestamp
            )
            db.add(log)

            result = await db.execute(
                select(Booking).where(
                    Booking.guest_id == data.guest_id,
                    Booking.status == BookingStatus.CHECKED_IN
                )
            )
            booking = result.scalar()
            if booking:
                log.booking_id = booking.id
                if "外" in data.camera_location:
                    log.direction = "in"
                elif "大厅" in data.camera_location:
                    log.direction = "pass"
                else:
                    log.direction = "pass"

            await db.commit()
            return {"status": "ok", "type": "guest", "guest_id": data.guest_id}

        return {"status": "ok", "type": "unknown"}

    except Exception as e:
        logger.error(f"处理检测结果失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/known-faces")
async def get_known_faces(db: AsyncSession = Depends(get_db)):
    """获取所有已登记人脸 (供 FaceWorker 加载)"""
    result = await db.execute(
        select(Guest).where(
            Guest.face_encoding != "",
            Guest.is_blacklisted == False
        )
    )
    guests = result.scalars().all()

    return [
        {
            "id": g.id,
            "name": g.name,
            "face_encoding": g.face_encoding,
            "face_image_path": g.face_image_path
        }
        for g in guests
    ]


@router.post("/register")
async def register_face(
    data: FaceRegistrationRequest,
    db: AsyncSession = Depends(get_db)
):
    """注册/更新客人人脸特征"""
    result = await db.execute(select(Guest).where(Guest.id == data.guest_id))
    guest = result.scalar()

    if not guest:
        raise HTTPException(status_code=404, detail="客人不存在")

    if data.face_encoding:
        guest.face_encoding = json.dumps(data.face_encoding)
    if data.face_image_path:
        guest.face_image_path = data.face_image_path
    guest.updated_at = datetime.now(timezone(timedelta(hours=8)))

    await db.commit()
    logger.info(f"已注册人脸: {guest.name} ({guest.id})")

    return {"status": "ok", "guest_id": guest.id, "name": guest.name}


@router.post("/match")
async def match_face(
    data: FaceMatchRequest,
    db: AsyncSession = Depends(get_db)
):
    """匹配单张人脸图片 (需要 FaceWorker 运行)"""
    try:
        import base64
        import numpy as np
        import cv2

        img_bytes = base64.b64decode(data.image_base64)
        nparr = np.frombuffer(img_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if img is None:
            raise HTTPException(status_code=400, detail="无效的图像数据")

        # 尝试导入引擎
        try:
            from app.services.face_recognition import face_engine
            if not face_engine._initialized:
                result = await db.execute(select(Guest).where(Guest.face_encoding != ""))
                for g in result.scalars():
                    try:
                        emb = json.loads(g.face_encoding)
                        face_engine.register_face(g.id, g.name, embedding=emb)
                    except:
                        pass

            faces = face_engine.detect_faces(img)
            if not faces:
                return FaceMatchResponse(is_match=False)

            embedding = face_engine.extract_embedding(img, faces[0])
            if embedding is None:
                return FaceMatchResponse(is_match=False)

            guest_id, guest_name, similarity = face_engine.match_face(embedding)
            return FaceMatchResponse(
                guest_id=guest_id, guest_name=guest_name,
                similarity=round(similarity, 4),
                is_match=guest_id is not None
            )
        except ImportError:
            return FaceMatchResponse(is_match=False)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"人脸匹配失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats")
async def get_face_stats():
    """获取人脸识别系统统计"""
    try:
        from app.services.face_recognition import face_engine
        return face_engine.get_stats()
    except ImportError:
        return {"error": "Face engine not available", "known_faces_count": 0, "initialized": False}
    except Exception as e:
        return {"error": str(e)}


@router.get("/trajectory/{guest_id}")
async def guest_trajectory(
    guest_id: str,
    start: Optional[str] = Query(None),
    end: Optional[str] = Query(None),
    limit: int = Query(100),
    db: AsyncSession = Depends(get_db)
):
    query = select(AccessLog).where(AccessLog.guest_id == guest_id)
    if start:
        query = query.where(AccessLog.timestamp >= datetime.fromisoformat(start))
    if end:
        query = query.where(AccessLog.timestamp <= datetime.fromisoformat(end))
    query = query.order_by(AccessLog.timestamp.desc()).limit(limit)
    result = await db.execute(query)
    logs = result.scalars().all()

    return [{
        "id": log.id, "camera_id": log.camera_id,
        "camera_location": log.camera_location,
        "event_type": log.event_type, "direction": log.direction,
        "confidence": log.confidence, "snapshot_path": log.snapshot_path,
        "timestamp": log.timestamp.isoformat()
    } for log in logs]


@router.get("/strangers")
async def get_strangers(
    handled: Optional[bool] = Query(None),
    limit: int = Query(50),
    db: AsyncSession = Depends(get_db)
):
    query = select(StrangerLog)
    if handled is not None:
        query = query.where(StrangerLog.is_handled == handled)
    query = query.order_by(StrangerLog.first_seen.desc()).limit(limit)
    result = await db.execute(query)
    logs = result.scalars().all()

    return [{
        "id": log.id, "stranger_label": log.stranger_label,
        "camera_id": log.camera_id, "camera_location": log.camera_location,
        "first_seen": log.first_seen.isoformat(), "last_seen": log.last_seen.isoformat(),
        "snapshot_path": log.snapshot_path, "is_handled": log.is_handled
    } for log in logs]


@router.post("/strangers/{stranger_id}/handle")
async def handle_stranger(
    stranger_id: str,
    action: str = Body(..., embed=True),
    name: Optional[str] = Body(None, embed=True),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(StrangerLog).where(StrangerLog.id == stranger_id))
    stranger = result.scalar()
    if not stranger:
        raise HTTPException(status_code=404, detail="记录不存在")
    stranger.is_handled = True
    stranger.handled_by = "admin"
    stranger.handled_at = datetime.now(timezone(timedelta(hours=8)))
    await db.commit()
    return {"status": "ok", "action": action}


# ── Worker 热加载 ──

@router.post("/worker/reload")
async def reload_worker():
    """通知 Worker 重新加载已知人脸列表"""
    global _reload_requested
    _reload_requested = True
    return {"status": "ok", "message": "reload signal sent"}

# ── Worker 心跳 & 状态 ──

_worker_status = {
    "online": False,
    "last_heartbeat": None,
    "stats": {},
    "version": "1.0.0"
}
_reload_requested = False

@router.post("/worker/heartbeat")
async def worker_heartbeat(stats: dict = Body(...)):
    """Worker 心跳上报"""
    global _worker_status, _reload_requested
    _worker_status["online"] = True
    _worker_status["last_heartbeat"] = datetime.now(timezone(timedelta(hours=8))).isoformat()
    _worker_status["stats"] = stats
    reload_flag = _reload_requested
    _reload_requested = False
    return {"status": "ok", "reload": reload_flag}

@router.get("/worker/status")
async def worker_status():
    """获取 Worker 运行状态"""
    return _worker_status

# ── 轨迹推送 (从 Worker) ──

_trajectory_store: Dict[str, dict] = {}

@router.post("/trajectories")
async def push_trajectories(data: dict = Body(...), db: AsyncSession = Depends(get_db)):
    """?? Worker ???????????"""
    global _trajectory_store
    from app.models.models import TrajectorySession

    now = datetime.now(timezone(timedelta(hours=8)))
    persisted = 0

    for traj in data.get("trajectories", []):
        _trajectory_store[traj["person_id"]] = traj

        person_id = traj.get("person_id", "")
        guest_id = traj.get("guest_id")
        guest_name = traj.get("guest_name", "")
        stranger_label = traj.get("stranger_label", "")

        for point in traj.get("trajectory", []):
            try:
                session = TrajectorySession(
                    person_id=person_id,
                    guest_id=guest_id,
                    guest_name=guest_name,
                    stranger_label=stranger_label,
                    camera_id=point.get("camera_id", ""),
                    camera_location=point.get("location", ""),
                    event_type=point.get("direction", "pass"),
                    direction=point.get("direction", ""),
                    session_start=now,
                    session_end=now,
                    appearance_count=traj.get("appearances", 1)
                )
                db.add(session)
                persisted += 1
            except Exception:
                pass

    await db.commit()

    # ???? (>1??)
    expired = []
    for pid, t in _trajectory_store.items():
        try:
            last = datetime.fromisoformat(t.get("last_seen", ""))
            if (now - last).total_seconds() > 3600:
                expired.append(pid)
        except:
            pass
    for pid in expired:
        del _trajectory_store[pid]

    return {"status": "ok", "stored": len(_trajectory_store), "persisted": persisted}

@router.get("/trajectories")
async def get_trajectories(limit: int = Query(50)):
    """获取所有人员轨迹"""
    items = list(_trajectory_store.values())
    items.sort(key=lambda x: x.get("last_seen", ""), reverse=True)
    return items[:limit]

@router.get("/trajectories/{person_id}")
async def get_person_trajectory(person_id: str):
    """获取指定人员轨迹"""
    traj = _trajectory_store.get(person_id)
    if not traj:
        return {"error": "not found"}
    return traj
