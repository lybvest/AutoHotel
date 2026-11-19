"""
轨迹分析服务
功能: 离店检测、夜间外出检测、闯入检测、尾随检测
"""
import asyncio
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict
from sqlalchemy import select, update, func, and_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.models.models import (
    AccessLog, StrangerLog, Alert, AlertType, AlertSeverity,
    Booking, BookingStatus, Guest, Room
)
from app.services.alert_service import create_alert

SENSITIVE_ZONES = ["3楼", "4楼", "5楼", "客房"]
PUBLIC_ZONES = ["大厅", "餐厅", "健身房"]
EXIT_ZONES = ["出口", "大门"]

CHECKOUT_SUSPECT_HOURS = 4
CHECKOUT_CONFIRM_HOURS = 24
NIGHT_OUT_RETURN_HOURS = 2
TAILGATING_WINDOW_SEC = 5
TAILGATING_MAX_PEOPLE = 1
CURFEW_START = 0
CURFEW_END = 6


def now_china():
    return datetime.now(timezone(timedelta(hours=8)))


def _ensure_aware(dt: datetime) -> datetime:
    # SQLite DateTime 列读回的是 naive 时间，按北京时间补上时区再参与比较
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone(timedelta(hours=8)))
    return dt


def is_curfew() -> bool:
    hour = now_china().hour
    return hour >= CURFEW_START and hour < CURFEW_END


def is_sensitive_zone(location: str) -> bool:
    for zone in SENSITIVE_ZONES:
        if zone in location:
            if not any(pub in location for pub in PUBLIC_ZONES):
                return True
    return False


def is_exit_zone(location: str) -> bool:
    for zone in EXIT_ZONES:
        if zone in location:
            return True
    return False


async def detect_checkout(db: AsyncSession):
    now = now_china()
    result = await db.execute(
        select(Booking)
        .options(selectinload(Booking.room), selectinload(Booking.guest))
        .where(Booking.status == BookingStatus.CHECKED_IN)
    )
    bookings = result.scalars().all()

    for booking in bookings:
        if not booking.guest_id:
            continue
        log_result = await db.execute(
            select(AccessLog)
            .where(AccessLog.guest_id == booking.guest_id)
            .order_by(AccessLog.timestamp.desc())
            .limit(1)
        )
        last_log = log_result.scalar()

        if not last_log:
            if booking.check_in_time:
                hours_since_checkin = (now - _ensure_aware(booking.check_in_time)).total_seconds() / 3600
                if hours_since_checkin > CHECKOUT_CONFIRM_HOURS:
                    await create_alert(
                        db, AlertType.LONG_STAY_NO_ACTIVITY,
                        f"客人无活动: {booking.guest.name if booking.guest else '未知'}",
                        f"房间 {booking.room.room_number if booking.room else ''} 入住 {hours_since_checkin:.0f} 小时无任何活动",
                        AlertSeverity.WARNING, "booking", booking.id
                    )
            continue

        hours_since_last = (now - _ensure_aware(last_log.timestamp)).total_seconds() / 3600

        if is_exit_zone(last_log.camera_location):
            if hours_since_last >= CHECKOUT_CONFIRM_HOURS:
                logger.info(f"确认离店: {booking.guest.name}, 房间 {booking.room.room_number if booking.room else ''}")
                booking.check_out_time = now
                booking.status = BookingStatus.CHECKED_OUT
                try:
                    from app.models.models import CleaningTask, CleaningTaskStatus
                    from app.services.room_service import set_room_dirty
                    await set_room_dirty(db, booking.room_id)
                    task = CleaningTask(room_id=booking.room_id, booking_id=booking.id, status=CleaningTaskStatus.PENDING)
                    db.add(task)
                    logger.info(f"清洁任务已生成: 房间 {booking.room.room_number if booking.room else ''}")
                except Exception as e:
                    logger.warning(f"清洁任务生成失败: {e}")
                try:
                    from app.services.lock_service import revoke_room_password
                    await revoke_room_password(db, booking.room_id)
                except Exception:
                    pass
                try:
                    from app.services.notification_service import notify_cleaning_task, notify_alert
                    room_no = booking.room.room_number if booking.room else ''
                    await notify_cleaning_task(room_no, '')
                    await notify_alert("info", "自动退房",
                        f"{booking.guest.name if booking.guest else '未知'} 房间 {room_no} 最后出现在 {last_log.camera_location} 已 {hours_since_last:.0f} 小时")
                except Exception:
                    pass
                await create_alert(
                    db, AlertType.LONG_STAY_NO_ACTIVITY,
                    f"自动退房: {booking.guest.name if booking.guest else '未知'}",
                    f"房间 {booking.room.room_number if booking.room else ''} 最后出现在 {last_log.camera_location} 已 {hours_since_last:.0f} 小时，自动退房",
                    AlertSeverity.INFO, "booking", booking.id
                )
            elif hours_since_last >= CHECKOUT_SUSPECT_HOURS:
                await create_alert(
                    db, AlertType.LONG_STAY_NO_ACTIVITY,
                    f"疑似离店: {booking.guest.name if booking.guest else '未知'}",
                    f"房间 {booking.room.room_number if booking.room else ''} 最后出现在 {last_log.camera_location} 已 {hours_since_last:.0f} 小时",
                    AlertSeverity.WARNING, "booking", booking.id
                )
    await db.commit()


async def detect_night_out(db: AsyncSession):
    if not is_curfew():
        return
    now = now_china()
    curfew_start = now.replace(hour=CURFEW_START, minute=0, second=0, microsecond=0)
    result = await db.execute(
        select(Booking)
        .options(selectinload(Booking.room), selectinload(Booking.guest))
        .where(Booking.status == BookingStatus.CHECKED_IN)
    )
    bookings = result.scalars().all()

    for booking in bookings:
        if not booking.guest_id:
            continue
        log_result = await db.execute(
            select(AccessLog)
            .where(AccessLog.guest_id == booking.guest_id, AccessLog.timestamp >= curfew_start, AccessLog.timestamp <= now)
            .order_by(AccessLog.timestamp.desc())
            .limit(5)
        )
        logs = log_result.scalars().all()
        exit_logs = [log for log in logs if is_exit_zone(log.camera_location)]
        if not exit_logs:
            continue
        last_exit = exit_logs[0]
        hours_since_exit = (now - _ensure_aware(last_exit.timestamp)).total_seconds() / 3600
        has_returned = any(log.timestamp > last_exit.timestamp and not is_exit_zone(log.camera_location) for log in logs)
        if not has_returned and hours_since_exit >= NIGHT_OUT_RETURN_HOURS:
            await create_alert(
                db, AlertType.CURFEW_VIOLATION,
                f"夜间外出未归: {booking.guest.name if booking.guest else '未知'}",
                f"房间 {booking.room.room_number if booking.room else ''} 于 {last_exit.timestamp.strftime('%H:%M')} 外出后已 {hours_since_exit:.0f} 小时未归",
                AlertSeverity.WARNING, "booking", booking.id
            )


async def detect_intrusion(db: AsyncSession):
    now = now_china()
    recent_window = now - timedelta(minutes=30)
    result = await db.execute(
        select(StrangerLog)
        .where(StrangerLog.last_seen >= recent_window, StrangerLog.is_handled == False)
        .order_by(StrangerLog.last_seen.desc())
    )
    strangers = result.scalars().all()
    for stranger in strangers:
        if is_sensitive_zone(stranger.camera_location):
            await create_alert(
                db, AlertType.STRANGER_DETECTED,
                f"闯入告警: 陌生人 {stranger.stranger_label}",
                f"位置: {stranger.camera_location}，首次发现: {stranger.first_seen.strftime('%H:%M:%S')}",
                AlertSeverity.CRITICAL, "stranger", stranger.id
            )


async def detect_tailgating(db: AsyncSession):
    now = now_china()
    window_start = now - timedelta(seconds=TAILGATING_WINDOW_SEC * 2)
    result = await db.execute(
        select(AccessLog).where(AccessLog.timestamp >= window_start).order_by(AccessLog.timestamp.desc())
    )
    logs = result.scalars().all()
    camera_groups: Dict[str, List[AccessLog]] = {}
    for log in logs:
        if log.camera_id not in camera_groups:
            camera_groups[log.camera_id] = []
        camera_groups[log.camera_id].append(log)
    for camera_id, cam_logs in camera_groups.items():
        if len(cam_logs) < 2:
            continue
        cam_logs.sort(key=lambda x: x.timestamp)
        for i in range(len(cam_logs)):
            window_logs = [cam_logs[i]]
            for j in range(i + 1, len(cam_logs)):
                diff = (cam_logs[j].timestamp - cam_logs[i].timestamp).total_seconds()
                if diff <= TAILGATING_WINDOW_SEC:
                    window_logs.append(cam_logs[j])
                else:
                    break
            if len(window_logs) > TAILGATING_MAX_PEOPLE:
                identified = [log for log in window_logs if log.guest_id]
                if len(identified) <= TAILGATING_MAX_PEOPLE:
                    camera_location = window_logs[0].camera_location
                    await create_alert(
                        db, AlertType.TAILGATING,
                        f"尾随告警: {camera_location}",
                        f"{len(window_logs)} 人在 {TAILGATING_WINDOW_SEC} 秒内通过，仅 {len(identified)} 人已认证",
                        AlertSeverity.WARNING, "camera", camera_id
                    )
                    break


async def get_guest_current_status(db: AsyncSession, guest_id: str) -> dict:
    result = await db.execute(
        select(AccessLog).where(AccessLog.guest_id == guest_id).order_by(AccessLog.timestamp.desc()).limit(20)
    )
    logs = result.scalars().all()
    if not logs:
        return {"status": "unknown", "last_seen": None, "location": None, "recent_logs": []}
    last = logs[0]
    status = "inside"
    if is_exit_zone(last.camera_location):
        status = "outside"
    elif is_sensitive_zone(last.camera_location):
        status = "in_room_area"
    hours_ago = (now_china() - _ensure_aware(last.timestamp)).total_seconds() / 3600
    if hours_ago > CHECKOUT_SUSPECT_HOURS:
        status = "likely_departed"
    return {
        "status": status,
        "last_seen": last.timestamp.isoformat(),
        "location": last.camera_location,
        "hours_ago": round(hours_ago, 1),
        "recent_logs": [{"camera": log.camera_location, "time": log.timestamp.isoformat(), "direction": log.direction} for log in logs[:5]]
    }


async def run_trajectory_analysis(db: AsyncSession):
    try:
        await detect_checkout(db)
        await detect_night_out(db)
        await detect_intrusion(db)
        await detect_tailgating(db)
    except Exception as e:
        logger.error(f"轨迹分析异常: {e}")
