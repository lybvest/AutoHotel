"""
告警引擎
功能: 告警升级、长时间无活动检测、告警统计
"""
import asyncio
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, update, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.models.models import Alert, AlertSeverity, AlertType, Booking, BookingStatus
from app.services.alert_service import create_alert
from app.services.notification_service import send_wechat_message, send_feishu_message

DEFAULT_RULES = {
    "alert_escalation_warning_minutes": 5,
    "alert_escalation_critical_minutes": 15,
    "alert_auto_resolve_hours": 72,
    "long_stay_no_activity_hours": 24,
    "checkout_suspect_hours": 4,
    "checkout_confirm_hours": 24,
    "night_out_return_hours": 2,
    "tailgating_window_seconds": 5,
    "worker_heartbeat_timeout_seconds": 30,
    "notification_channels": "websocket,wechat,feishu",
}


def _ensure_aware(dt: datetime) -> datetime:
    # SQLite DateTime 列读回的是 naive 时间，按北京时间补上时区再参与比较
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone(timedelta(hours=8)))
    return dt


async def get_rule(db: AsyncSession, key: str, default=None):
    try:
        from app.models.models import SystemConfig
        result = await db.execute(
            select(SystemConfig).where(SystemConfig.key == key)
        )
        config = result.scalar()
        if config and config.value:
            return config.value
    except Exception:
        pass
    return DEFAULT_RULES.get(key, default)


async def run_alert_escalation(db: AsyncSession):
    now = datetime.now(timezone(timedelta(hours=8)))
    warn_minutes = int(await get_rule(db, "alert_escalation_warning_minutes", 5))
    crit_minutes = int(await get_rule(db, "alert_escalation_critical_minutes", 15))
    auto_resolve_hours = int(await get_rule(db, "alert_auto_resolve_hours", 72))

    result = await db.execute(
        select(Alert).where(Alert.is_resolved == False)
    )
    alerts = result.scalars().all()
    escalated = 0

    for alert in alerts:
        age_minutes = (now - _ensure_aware(alert.created_at)).total_seconds() / 60
        if alert.severity == AlertSeverity.WARNING and age_minutes >= warn_minutes:
            alert.severity = AlertSeverity.CRITICAL
            alert.title = f"[Escalated] {alert.title}"
            escalated += 1
            logger.info(f"Alert escalated: {alert.title} (WARNING->CRITICAL, {age_minutes:.0f}min)")
            try:
                msg = f"[Alert Escalated] {alert.title}\n{alert.message}\nDuration: {age_minutes:.0f} min"
                await send_wechat_message(msg)
                await send_feishu_message(msg)
            except Exception:
                pass
        elif alert.severity == AlertSeverity.CRITICAL and age_minutes >= crit_minutes:
            try:
                msg = f"[CRITICAL] {alert.title}\n{alert.message}\nDuration: {age_minutes:.0f} min, action required!"
                await send_wechat_message(msg)
                await send_feishu_message(msg)
                logger.warning(f"Critical alert: {alert.title}")
            except Exception:
                pass
        elif age_minutes >= auto_resolve_hours * 60:
            alert.is_resolved = True
            alert.resolved_by = "system_auto"
            alert.resolved_at = now
            logger.info(f"Alert auto-resolved: {alert.title}")

    await db.commit()
    if escalated > 0:
        logger.info(f"Alert escalation: {escalated} escalated")


async def check_long_stay_no_activity(db: AsyncSession):
    now = datetime.now(timezone(timedelta(hours=8)))
    hours_threshold = int(await get_rule(db, "long_stay_no_activity_hours", 24))

    result = await db.execute(
        select(Booking)
        .options(selectinload(Booking.room), selectinload(Booking.guest))
        .where(Booking.status == BookingStatus.CHECKED_IN)
    )
    bookings = result.scalars().all()

    for booking in bookings:
        if not booking.guest_id or not booking.check_in_time:
            continue
        from app.models.models import AccessLog
        log_result = await db.execute(
            select(AccessLog)
            .where(AccessLog.guest_id == booking.guest_id)
            .order_by(AccessLog.timestamp.desc())
            .limit(1)
        )
        last_log = log_result.scalar()
        last_activity = _ensure_aware(last_log.timestamp) if last_log else _ensure_aware(booking.check_in_time)
        hours_since = (now - last_activity).total_seconds() / 3600

        if hours_since >= hours_threshold:
            room_no = booking.room.room_number if booking.room else ''
            guest_name = booking.guest.name if booking.guest else 'Unknown'
            existing = await db.execute(
                select(Alert).where(
                    Alert.alert_type == AlertType.LONG_STAY_NO_ACTIVITY,
                    Alert.related_entity_id == booking.id,
                    Alert.is_resolved == False
                )
            )
            if existing.scalar():
                continue
            await create_alert(
                db, AlertType.LONG_STAY_NO_ACTIVITY,
                f"No activity: {guest_name}",
                f"Room {room_no} no activity for {hours_since:.0f} hours",
                AlertSeverity.WARNING, "booking", booking.id
            )


async def get_alert_stats(db: AsyncSession) -> dict:
    now = datetime.now(timezone(timedelta(hours=8)))
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    total = await db.execute(select(func.count(Alert.id)))
    pending = await db.execute(select(func.count(Alert.id)).where(Alert.is_resolved == False))
    today = await db.execute(select(func.count(Alert.id)).where(Alert.created_at >= today_start))
    critical = await db.execute(
        select(func.count(Alert.id)).where(
            Alert.is_resolved == False, Alert.severity == AlertSeverity.CRITICAL
        )
    )
    type_stats = await db.execute(
        select(Alert.alert_type, func.count(Alert.id))
        .where(Alert.is_resolved == False)
        .group_by(Alert.alert_type)
    )
    return {
        "total": total.scalar() or 0,
        "pending": pending.scalar() or 0,
        "today": today.scalar() or 0,
        "critical_pending": critical.scalar() or 0,
        "by_type": [
            {"type": row[0].value if hasattr(row[0], 'value') else str(row[0]), "count": row[1]}
            for row in type_stats.all()
        ]
    }


async def run_alert_engine(db: AsyncSession):
    try:
        await run_alert_escalation(db)
        await check_long_stay_no_activity(db)
    except Exception as e:
        logger.error(f"Alert engine error: {e}")
