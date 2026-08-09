"""???? API"""
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.models import Room, Booking, BookingStatus, RoomStatus

router = APIRouter(prefix="/api/calendar", tags=["????"])


def _to_date(val):
    if val is None:
        return None
    if hasattr(val, "date"):
        return val.date()
    if isinstance(val, str):
        try:
            return datetime.strptime(val[:10], "%Y-%m-%d").date()
        except (ValueError, TypeError):
            return None
    return None


@router.get("/room-status")
async def room_calendar(
    start_date: str = Query(""),
    end_date: str = Query(""),
    db: AsyncSession = Depends(get_db)
):
    today = datetime.now(timezone(timedelta(hours=8))).date()

    if not start_date:
        start = today
    else:
        start = datetime.strptime(start_date, "%Y-%m-%d").date()
    if not end_date:
        end = today + timedelta(days=30)
    else:
        end = datetime.strptime(end_date, "%Y-%m-%d").date()

    result = await db.execute(select(Room).order_by(Room.floor, Room.room_number))
    rooms = result.scalars().all()

    bookings_result = await db.execute(
        select(Booking).where(
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.CHECKED_IN]),
            Booking.expected_check_out >= start,
            Booking.expected_check_in <= end
        )
    )
    bookings = bookings_result.scalars().all()

    dates = []
    d = start
    while d <= end:
        dates.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=1)

    room_matrix = []
    for room in rooms:
        row = {
            "room_id": room.id,
            "room_number": room.room_number,
            "floor": room.floor,
            "status": room.status.value if hasattr(room.status, "value") else str(room.status),
            "dates": {}
        }

        since_date = _to_date(room.status_since)
        until_date = _to_date(room.status_until)

        for date_str in dates:
            date = datetime.strptime(date_str, "%Y-%m-%d").date()
            state = "available"

            # ---- ???1: ??????? (??/??) ----
            # ??????????????????? status_since/status_until ??????
            if room.status in (RoomStatus.DIRTY, RoomStatus.MAINTENANCE):
                if since_date is not None:
                    in_range = date >= since_date
                    if until_date is not None and date > until_date:
                        in_range = False
                    if in_range:
                        state = "dirty" if room.status == RoomStatus.DIRTY else "maintenance"
                else:
                    # ??????????
                    state = "dirty" if room.status == RoomStatus.DIRTY else "maintenance"

            # ---- ???2: ??????? (??/??) ----
            # ????????????????????
            if room.status in (RoomStatus.OCCUPIED, RoomStatus.RESERVED):
                has_booking = False
                for bk in bookings:
                    if bk.room_id != room.id:
                        continue
                    has_booking = True
                    bk_in = _to_date(bk.expected_check_in)
                    bk_out = _to_date(bk.expected_check_out)
                    if bk_in and bk_out and bk_in <= date < bk_out:
                        if bk.status == BookingStatus.CHECKED_IN:
                            state = "occupied"
                        else:
                            state = "booked"
                        break
                # ?????????????? status_since ????
                # ???????????????? available?????
                if not has_booking and state == "available":
                    if since_date is not None:
                        in_range = date >= since_date
                        if until_date is not None and date > until_date:
                            in_range = False
                        if in_range:
                            state = "occupied" if room.status == RoomStatus.OCCUPIED else "booked"
                    else:
                        state = "occupied" if room.status == RoomStatus.OCCUPIED else "booked"

            # ---- ???3: ???????????? ----
            if state == "available":
                for bk in bookings:
                    if bk.room_id != room.id:
                        continue
                    bk_in = _to_date(bk.expected_check_in)
                    bk_out = _to_date(bk.expected_check_out)
                    if bk_in and bk_out and bk_in <= date < bk_out:
                        if bk.status == BookingStatus.CHECKED_IN:
                            state = "occupied"
                        else:
                            state = "booked"
                        break

            row["dates"][date_str] = state

        room_matrix.append(row)

    return {
        "dates": dates,
        "rooms": room_matrix,
        "total_rooms": len(rooms),
        "start_date": start.strftime("%Y-%m-%d"),
        "end_date": end.strftime("%Y-%m-%d"),
    }
