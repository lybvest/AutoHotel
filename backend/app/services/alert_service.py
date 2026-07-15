"""预警服务"""
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Alert, AlertType, AlertSeverity

async def create_alert(db: AsyncSession, alert_type: AlertType, title: str,
                       message: str = "", severity: AlertSeverity = AlertSeverity.WARNING,
                       entity_type: str = "", entity_id: str = "") -> Alert:
    alert = Alert(alert_type=alert_type, severity=severity, title=title,
                  message=message, related_entity_type=entity_type,
                  related_entity_id=entity_id)
    db.add(alert)
    await db.commit()
    await db.refresh(alert)

    # WebSocket 广播
    try:
        from app.main import ws_manager
        await ws_manager.broadcast({
            "type": "new_alert",
            "data": {
                "id": alert.id, "alert_type": alert.alert_type.value,
                "severity": alert.severity.value, "title": alert.title,
                "message": alert.message, "created_at": alert.created_at.isoformat()
            }
        })
    except Exception:
        pass

    return alert

async def get_alerts(db: AsyncSession, resolved: bool | None = None, limit: int = 50):
    q = select(Alert)
    if resolved is not None:
        q = q.where(Alert.is_resolved == resolved)
    q = q.order_by(Alert.created_at.desc()).limit(limit)
    result = await db.execute(q)
    return result.scalars().all()

async def resolve_alert(db: AsyncSession, alert_id: str, resolved_by: str = "system"):
    await db.execute(update(Alert).where(Alert.id == alert_id).values(
        is_resolved=True, resolved_by=resolved_by, resolved_at=datetime.now(timezone(timedelta(hours=8)))
    ))
    await db.commit()

async def get_pending_alert_count(db: AsyncSession) -> int:
    from sqlalchemy import func
    result = await db.execute(
        select(func.count(Alert.id)).where(Alert.is_resolved == False)
    )
    return result.scalar() or 0

async def check_blacklist(db: AsyncSession, guest_id: str, guest_name: str):
    from app.services.guest_service import get_guest
    guest = await get_guest(db, guest_id)
    if guest and guest.is_blacklisted:
        await create_alert(db, AlertType.BLACKLIST_MATCH,
            f"黑名单客人 {guest_name}", f"原因: {guest.blacklist_reason}",
            AlertSeverity.CRITICAL, "guest", guest_id)

async def check_curfew(db: AsyncSession, is_guest: bool, person_label: str):
    from app.core.config import settings
    now = datetime.now(timezone(timedelta(hours=8)))
    hour = (now.hour + 8) % 24
    if settings.CURFEW_START_HOUR <= hour < settings.CURFEW_END_HOUR:
        return False
    if not is_guest:
        await create_alert(db, AlertType.CURFEW_VIOLATION,
            f"宵禁时段非客人 {person_label} 试图进入",
            severity=AlertSeverity.WARNING)
        return False
    return True

async def check_long_stay(db: AsyncSession, room_id: str, hours: int = 24):
    from app.services.room_service import get_room
    room = await get_room(db, room_id)
    if room:
        await create_alert(db, AlertType.LONG_STAY_NO_ACTIVITY,
            f"房间 {room.room_number} 客人 {hours} 小时无活动记录",
            severity=AlertSeverity.WARNING, entity_type="room", entity_id=room_id)
