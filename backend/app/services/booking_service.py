"""订单/入住/退房服务"""
import uuid
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, update, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import (
    Booking, Room, Guest, BookingStatus, BookingSource,
    RoomStatus, CleaningTask, CleaningTaskStatus
)
from app.services.guest_service import create_or_get_guest
from app.services.room_service import get_room, set_room_dirty, set_room_available
from app.services.audit_service import log_action

def generate_booking_no() -> str:
    return f"BK{uuid.uuid4().hex[:12].upper()}"

async def get_bookings(db: AsyncSession, status: str | None = None,
                       source: str | None = None, limit: int = 50):
    q = select(Booking).options(
        selectinload(Booking.guest), selectinload(Booking.room).selectinload(Room.room_type)
    )
    if status:
        try: q = q.where(Booking.status == BookingStatus(status))
        except ValueError: pass
    if source:
        try: q = q.where(Booking.source == BookingSource(source))
        except ValueError: pass
    q = q.order_by(Booking.created_at.desc()).limit(limit)
    result = await db.execute(q)
    return result.scalars().all()

async def get_booking(db: AsyncSession, booking_id: str):
    result = await db.execute(
        select(Booking).options(
            selectinload(Booking.guest),
            selectinload(Booking.room).selectinload(Room.room_type)
        ).where(Booking.id == booking_id)
    )
    return result.scalar_one_or_none()

async def create_booking(db: AsyncSession, data: dict, operator: str = "system") -> Booking:
    # Handle face image (base64 from frontend camera capture)
    face_encoding = data.get("face_encoding", "")
    face_image_path = data.get("face_image_path", "")
    if not face_image_path and data.get("face_image_base64"):
        try:
            import base64, os
            from pathlib import Path
            snap_dir = Path("E:/codeX/AutoHotel/backend/data/snapshots")
            snap_dir.mkdir(parents=True, exist_ok=True)
            img_bytes = base64.b64decode(data["face_image_base64"])
            filename = f"guest_{data['guest_id_card']}_{int(__import__('time').time())}.jpg"
            filepath = snap_dir / filename
            with open(filepath, "wb") as f:
                f.write(img_bytes)
            face_image_path = str(filepath)
        except Exception as e:
            import logging
            logging.getLogger("autohotel").warning(f"Failed to save face image: {e}")

    guest = await create_or_get_guest(
        db, data["guest_name"], data["guest_id_card"],
        data.get("guest_phone", ""), data.get("guest_gender", "unknown"),
        face_encoding=face_encoding,
        face_image_path=face_image_path
    )
    if guest.is_blacklisted:
        raise ValueError(f"客人 {guest.name} 在黑名单中: {guest.blacklist_reason}")

    room = await get_room(db, data["room_id"])
    if not room or room.status != RoomStatus.AVAILABLE:
        raise ValueError("房间不可用")

    booking = Booking(
        booking_no=generate_booking_no(),
        guest_id=guest.id, room_id=data["room_id"],
        source=data.get("source", BookingSource.WALK_IN),
        platform_order_id=data.get("platform_order_id", ""),
        expected_check_in=data["expected_check_in"],
        expected_check_out=data["expected_check_out"],
        deposit=data.get("deposit", 0.0),
        room_price=data.get("room_price", 0.0),
        remark=data.get("remark", ""),
        status=BookingStatus.CONFIRMED
    )
    db.add(booking)
    await db.execute(update(Room).where(Room.id == data["room_id"]).values(
        status=RoomStatus.RESERVED,
        status_since=data["expected_check_in"],
        status_until=data["expected_check_out"]
    ))
    await db.commit()
    await log_action(db, operator, "create_booking", "booking", booking.id,
                     {"booking_no": booking.booking_no, "room": room.room_number,
                      "guest": guest.name, "source": data.get("source", "walk_in")})
    return await get_booking(db, booking.id)

async def check_in(db: AsyncSession, booking_id: str, payment_method: str = "cash",
                   operator: str = "system") -> Booking:
    booking = await get_booking(db, booking_id)
    if not booking:
        raise ValueError("订单不存在")
    if booking.status not in (BookingStatus.CONFIRMED, BookingStatus.PENDING):
        raise ValueError(f"订单状态 {booking.status} 不可办理入住")

    days = (booking.expected_check_out - booking.expected_check_in).days
    days = max(days, 1)
    booking.total_price = booking.room_price * days
    booking.check_in_time = datetime.now(timezone(timedelta(hours=8)))
    booking.status = BookingStatus.CHECKED_IN
    booking.is_paid = True
    booking.payment_method = payment_method

    await db.execute(update(Room).where(Room.id == booking.room_id).values(
        status=RoomStatus.OCCUPIED,
        status_since=datetime.now(timezone(timedelta(hours=8))),
        status_until=booking.expected_check_out
    ))
    await db.commit()
    await log_action(db, operator, "check_in", "booking", booking.id,
                     {"room": booking.room.room_number if booking.room else "",
                      "guest": booking.guest.name if booking.guest else "",
                      "payment": payment_method})
    return await get_booking(db, booking.id)

async def check_out(db: AsyncSession, booking_id: str, operator: str = "system") -> Booking:
    booking = await get_booking(db, booking_id)
    if not booking:
        raise ValueError("订单不存在")
    if booking.status != BookingStatus.CHECKED_IN:
        raise ValueError("订单未处于入住状态")

    booking.check_out_time = datetime.now(timezone(timedelta(hours=8)))
    booking.status = BookingStatus.CHECKED_OUT

    await set_room_dirty(db, booking.room_id)

    task = CleaningTask(room_id=booking.room_id, booking_id=booking.id,
                        status=CleaningTaskStatus.PENDING)
    db.add(task)
    await db.commit()
    await log_action(db, operator, "check_out", "booking", booking.id,
                     {"room": booking.room.room_number if booking.room else "",
                      "guest": booking.guest.name if booking.guest else ""})
    return await get_booking(db, booking.id)

async def get_today_stats(db: AsyncSession) -> dict:
    today = datetime.now(timezone(timedelta(hours=8))).date()
    checkins = await db.execute(
        select(func.count(Booking.id)).where(
            func.date(Booking.check_in_time) == today,
            Booking.status == BookingStatus.CHECKED_IN
        ))
    checkouts = await db.execute(
        select(func.count(Booking.id)).where(
            func.date(Booking.check_out_time) == today,
            Booking.status == BookingStatus.CHECKED_OUT
        ))
    revenue = await db.execute(
        select(func.coalesce(func.sum(Booking.total_price), 0)).where(
            func.date(Booking.check_in_time) == today,
            Booking.status == BookingStatus.CHECKED_IN
        ))
    return {
        "today_check_ins": checkins.scalar() or 0,
        "today_check_outs": checkouts.scalar() or 0,
        "today_revenue": float(revenue.scalar() or 0)
    }
