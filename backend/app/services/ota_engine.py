"""OTA 自动分房策略引擎"""
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Room, RoomType, RoomStatus, Booking, BookingStatus

class RoomAssignStrategy:
    @staticmethod
    async def by_room_type(db: AsyncSession, room_type_code: str) -> Room | None:
        result = await db.execute(
            select(Room)
            .options(selectinload(Room.room_type))
            .where(
                Room.room_type.has(RoomType.code == room_type_code),
                Room.status == RoomStatus.AVAILABLE
            ).order_by(Room.floor, Room.room_number)
        )
        return result.scalars().first()

    @staticmethod
    async def any_available(db: AsyncSession, preferred_floor: int | None = None) -> Room | None:
        q = select(Room).where(Room.status == RoomStatus.AVAILABLE)
        if preferred_floor:
            q = q.where(Room.floor == preferred_floor)
        q = q.order_by(Room.floor, Room.room_number)
        result = await db.execute(q)
        room = result.scalars().first()
        if not room and preferred_floor:
            result = await db.execute(
                select(Room).where(Room.status == RoomStatus.AVAILABLE)
                .order_by(Room.floor, Room.room_number)
            )
            room = result.scalars().first()
        return room

    @staticmethod
    async def least_used_floor(db: AsyncSession) -> Room | None:
        occupied = await db.execute(
            select(Room.floor, func.count(Room.id).label("cnt"))
            .where(Room.status == RoomStatus.OCCUPIED)
            .group_by(Room.floor)
        )
        floor_occ = {row.floor: row.cnt for row in occupied}
        available = await db.execute(
            select(Room).where(Room.status == RoomStatus.AVAILABLE)
            .order_by(Room.floor, Room.room_number)
        )
        rooms = available.scalars().all()
        if not rooms:
            return None
        return min(rooms, key=lambda r: floor_occ.get(r.floor, 0))


def _parse_date(date_str: str) -> datetime:
    """解析日期字符串，支持多种格式"""
    for fmt in ["%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"]:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    return datetime.now(timezone(timedelta(hours=8)))


async def auto_assign_ota_order(db: AsyncSession, ota_order: dict) -> Booking | None:
    from app.services.booking_service import create_booking

    room_type_code = ota_order.get("room_type_code", "")
    room = await RoomAssignStrategy.by_room_type(db, room_type_code)
    if not room:
        room = await RoomAssignStrategy.any_available(db)
    if not room:
        return None

    check_in = _parse_date(ota_order["check_in"])
    check_out = _parse_date(ota_order["check_out"])
    if check_out <= check_in:
        check_out = check_in.replace(hour=check_in.hour + 24)

    booking = await create_booking(db, {
        "guest_name": ota_order["guest_name"],
        "guest_id_card": ota_order.get("guest_id_card", ""),
        "guest_phone": ota_order.get("guest_phone", ""),
        "room_id": room.id,
        "source": ota_order.get("platform", "other"),
        "platform_order_id": ota_order.get("platform_order_id", ""),
        "expected_check_in": check_in,
        "expected_check_out": check_out,
        "room_price": ota_order.get("price", 0),
        "deposit": 0,
        "remark": f"OTA自动分房: {ota_order.get('platform', '')}"
    }, operator="OTA_SYSTEM")
    return booking


async def get_room_type_availability(db: AsyncSession, date: str = "", room_type_id: str | None = None):
    q = select(RoomType)
    if room_type_id:
        q = q.where(RoomType.id == room_type_id)
    result = await db.execute(q)
    types = result.scalars().all()

    availability = []
    for rt in types:
        total = await db.execute(select(func.count(Room.id)).where(Room.room_type_id == rt.id))
        available = await db.execute(
            select(func.count(Room.id)).where(Room.room_type_id == rt.id, Room.status == RoomStatus.AVAILABLE)
        )
        availability.append({
            "room_type_id": rt.id, "name": rt.name, "code": rt.code,
            "base_price": rt.base_price,
            "total": total.scalar() or 0,
            "available": available.scalar() or 0,
        })
    return availability
