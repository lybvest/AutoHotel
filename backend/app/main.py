"""AutoHotel 智慧酒店管理系统 —— 入口"""
import asyncio
import time
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from app.core.config import settings
from app.core.database import init_db

# Request logging
logger = logging.getLogger("autohotel")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# Rate limiter
limiter = Limiter(key_func=get_remote_address)
from app.api import rooms, guests, bookings, cleaning, alerts, visitors, surveillance, dashboard, auth, system, audit, ota_api, export, smart_api, calendar_api, operations_api, report_api, face_recognition

class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []
        self._lock = asyncio.Lock()
        self._redis = None

    async def _init_redis(self):
        if self._redis is not None:
            return
        try:
            import redis.asyncio as aioredis
            self._redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
            await self._redis.ping()
        except Exception:
            self._redis = None

    async def connect(self, ws: WebSocket):
        await ws.accept()
        async with self._lock:
            self.active.append(ws)

    async def disconnect(self, ws: WebSocket):
        async with self._lock:
            if ws in self.active:
                self.active.remove(ws)

    async def broadcast(self, message: dict):
        import json as _json
        async with self._lock:
            sockets = self.active[:]
        for ws in sockets:
            try:
                await ws.send_json(message)
            except Exception:
                async with self._lock:
                    if ws in self.active:
                        self.active.remove(ws)
        # Also publish to Redis for cross-process broadcast
        try:
            await self._init_redis()
            if self._redis:
                await self._redis.publish("ws:broadcast", _json.dumps(message, default=str))
        except Exception:
            pass

ws_manager = ConnectionManager()

async def status_auto_transition_task():
    """后台任务：预订超时检测 + 过期清理"""
    from app.core.database import async_session
    from sqlalchemy import select, update
    from sqlalchemy.orm import selectinload
    from app.models.models import Room, RoomStatus, Booking, BookingStatus, Alert, AlertType, AlertSeverity
    from datetime import datetime, timedelta, timezone

    while True:
        try:
            async with async_session() as db:
                now = datetime.now(timezone(timedelta(hours=8)))

                # 阶段1: 检测未按时入住的预订（预计入住时间已过2小时）
                result = await db.execute(
                    select(Booking)
                    .options(selectinload(Booking.guest))
                    .where(
                        Booking.status == BookingStatus.CONFIRMED,
                        Booking.expected_check_in < now - timedelta(hours=2)
                    )
                )
                overdue_bookings = result.scalars().all()
                for booking in overdue_bookings:
                    # 改为 no_show 状态
                    await db.execute(update(Booking).where(Booking.id == booking.id).values(
                        status=BookingStatus.NO_SHOW
                    ))
                    # 创建预警
                    alert = Alert(
                        alert_type=AlertType.LONG_STAY_NO_ACTIVITY,
                        severity=AlertSeverity.WARNING,
                        title=f"客人未按时入住 - {booking.guest.name if booking.guest else '未知'}",
                        message=f"订单 {booking.booking_no} 预计 {booking.expected_check_in.strftime('%m/%d %H:%M')} 入住，已超时2小时。房间保持已预订状态，请前台跟进处理。",
                        related_entity_type="booking",
                        related_entity_id=booking.id
                    )
                    db.add(alert)

                # 阶段2: 清理已过期的预订（退房日期已过）
                result = await db.execute(
                    select(Room).where(
                        Room.status == RoomStatus.RESERVED,
                        Room.status_until.isnot(None),
                        Room.status_until < now
                    )
                )
                rooms = result.scalars().all()
                for room in rooms:
                    await db.execute(update(Room).where(Room.id == room.id).values(
                        status=RoomStatus.AVAILABLE, status_until=None, status_since=None
                    ))
                    await db.execute(update(Booking).where(
                        Booking.room_id == room.id,
                        Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.NO_SHOW])
                    ).values(status=BookingStatus.CANCELLED))

                await db.commit()

                # 阶段3: OTA 订单自动拉取（模拟轮询）
                try:
                    from app.models.models import OTAPlatform
                    platforms = await db.execute(select(OTAPlatform).where(OTAPlatform.is_enabled == True))
                    platforms = platforms.scalars().all()
                    for p in platforms:
                        # 实际对接各平台API拉取订单
                        # 当前为模拟：如果平台有API密钥，尝试拉取
                        if p.api_key and p.api_secret:
                            from app.services.ota_engine import auto_assign_ota_order
                            from app.models.models import OTASyncLog
                            # 模拟拉取（实际应调用平台API）
                            log = OTASyncLog(
                                platform_name=p.name,
                                action='pull_orders',
                                status='success',
                                detail='模拟拉取：API对接待实现'
                            )
                            db.add(log)
                    await db.commit()
                except Exception as e:
                    logging.getLogger("autohotel").warning(f"OTA sync failed: {e}")

                # 阶段4: 轨迹分析
                try:
                    from app.services.trajectory_service import run_trajectory_analysis
                    await run_trajectory_analysis(db)
                except Exception as e:
                    logging.getLogger("autohotel").warning(f"Trajectory analysis error: {e}")

                # 阶段5: Worker 健康检查
                try:
                    from app.services.surveillance_service import check_worker_health, check_camera_health
                    await check_worker_health(db)
                    await check_camera_health(db)
                except Exception as e:
                    logging.getLogger("autohotel").warning(f"Health check error: {e}")

                # 阶段6: 告警升级 & 长时无活动检测
                try:
                    from app.services.alert_engine import run_alert_engine
                    await run_alert_engine(db)
                except Exception as e:
                    logging.getLogger("autohotel").warning(f"Alert engine error: {e}")
        except Exception as e:
            logging.getLogger("autohotel").warning(f"Status auto-transition task error: {e}")

        await asyncio.sleep(60)  # 每60秒执行一次

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    task = asyncio.create_task(status_auto_transition_task())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass

app = FastAPI(title=settings.APP_NAME, version=settings.VERSION, lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS.split(",") if settings.CORS_ORIGINS != "*" else ["*"],
    allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    duration = time.time() - start
    logger.info(f"{request.method} {request.url.path} -> {response.status_code} ({duration:.3f}s)")
    return response

app.include_router(auth.router)
app.include_router(system.router)
app.include_router(rooms.router)
app.include_router(guests.router)
app.include_router(bookings.router)
app.include_router(cleaning.router)
app.include_router(alerts.router)
app.include_router(visitors.router)
app.include_router(surveillance.router)
app.include_router(face_recognition.router)
app.include_router(dashboard.router)
app.include_router(audit.router)
app.include_router(ota_api.router)
app.include_router(export.router)
app.include_router(smart_api.router)
app.include_router(calendar_api.router)
app.include_router(operations_api.router)
app.include_router(report_api.router)

@app.get("/api/health")
async def health():
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.VERSION}

@app.websocket("/ws/alerts")
async def ws_alerts(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)

@app.websocket("/ws/rooms")
async def ws_rooms(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
