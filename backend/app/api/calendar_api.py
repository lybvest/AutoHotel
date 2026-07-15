"""房态日历 API"""
from datetime import datetime, timezone, timedelta, timedelta
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.models import Room, Booking, BookingStatus, RoomStatus


# Cache disabled for real-time accuracy

router = APIRouter(prefix="/api/calendar", tags=["房态日历"])

@router.get("/room-status")
async def room_calendar(
    start_date: str = Query(""),
    end_date: str = Query(""),
    db: AsyncSession = Depends(get_db)
):
    """返回每个房间在日期范围内的状态矩阵"""
    today = datetime.now(timezone(timedelta(hours=8))).date()
    # No cache - room status changes must be reflected immediately
    if not start_date:
        start = today
    else:
        start = datetime.strptime(start_date, "%Y-%m-%d").date()
    if not end_date:
        end = today + timedelta(days=30)
    else:
        end = datetime.strptime(end_date, "%Y-%m-%d").date()

    # 所有房间
    result = await db.execute(select(Room).order_by(Room.floor, Room.room_number))
    rooms = result.scalars().all()

    # 所有订单（在日期范围内的）
    bookings_result = await db.execute(
        select(Booking).where(
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.CHECKED_IN]),
            Booking.expected_check_out >= start,
            Booking.expected_check_in <= end
        )
    )
    bookings = bookings_result.scalars().all()

    # 构建日期列表
    dates = []
    d = start
    while d <= end:
        dates.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=1)

    # 构建房间状态矩阵
    room_matrix = []
    for room in rooms:
        row = {
            "room_id": room.id,
            "room_number": room.room_number,
            "floor": room.floor,
            "status": room.status.value if hasattr(room.status, 'value') else str(room.status),
            "dates": {}
        }
        for date_str in dates:
            date = datetime.strptime(date_str, "%Y-%m-%d").date()
            # 默认该房间当天可用
            state = "available"

            # 检查房间状态的时间范围 (status_since / status_until)
            if room.status in (RoomStatus.DIRTY, RoomStatus.MAINTENANCE, RoomStatus.RESERVED, RoomStatus.OCCUPIED):
                if room.status_since and room.status_until:
                    # status_since/until are stored as naive local time, convert to date for comparison
                    since_date = room.status_since.date() if hasattr(room.status_since, 'date') else room.status_since
                    until_date = room.status_until.date() if hasattr(room.status_until, 'date') else room.status_until
                    if since_date <= date <= until_date:
                        if room.status == RoomStatus.DIRTY:
                            state = "dirty"
                        elif room.status == RoomStatus.MAINTENANCE:
                            state = "maintenance"
                        elif room.status == RoomStatus.OCCUPIED:
                            state = "occupied"
                        elif room.status == RoomStatus.RESERVED:
                            state = "booked"
                elif room.status_since and not room.status_until:
                    since_date = room.status_since.date() if hasattr(room.status_since, 'date') else room.status_since
                    if date >= since_date:
                        if room.status == RoomStatus.DIRTY:
                            state = "dirty"
                        elif room.status == RoomStatus.MAINTENANCE:
                            state = "maintenance"
                        elif room.status == RoomStatus.OCCUPIED:
                            state = "occupied"
                        elif room.status == RoomStatus.RESERVED:
                            state = "booked"

            # 检查是否被预订（订单）
            for bk in bookings:
                if bk.room_id != room.id:
                    continue
                bk_check_in = bk.expected_check_in.date() if hasattr(bk.expected_check_in, 'date') else bk.expected_check_in
                bk_check_out = bk.expected_check_out.date() if hasattr(bk.expected_check_out, 'date') else bk.expected_check_out
                if bk_check_in <= date < bk_check_out:
                    if bk.status == BookingStatus.CHECKED_IN:
                        state = "occupied"
                    elif state == "available":
                        state = "booked"
                    break
            # 如果房间是脏房/维修但没有设置时间范围，全局生效
            if state == "available" and not room.status_since:
                if room.status == RoomStatus.DIRTY:
                    state = "dirty"
                elif room.status == RoomStatus.MAINTENANCE:
                    state = "maintenance"
                elif room.status == RoomStatus.OCCUPIED:
                    state = "occupied"
                elif room.status == RoomStatus.RESERVED:
                    state = "booked"
            row["dates"][date_str] = state
        room_matrix.append(row)

    result = {
        "dates": dates,
        "rooms": room_matrix,
        "total_rooms": len(rooms),
        "start_date": start.strftime("%Y-%m-%d"),
        "end_date": end.strftime("%Y-%m-%d"),
    }
# Cache disabled for real-time accuracy
    return result
