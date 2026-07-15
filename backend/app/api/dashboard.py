"""仪表盘 API"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.schemas.schemas import DashboardStats
from app.services.room_service import get_dashboard_stats
from app.services.booking_service import get_today_stats
from app.services.alert_service import get_pending_alert_count

router = APIRouter(prefix="/api/dashboard", tags=["仪表盘"])

@router.get("/stats",
            summary="?????",
            description="??????/??/?????????????????")
async def dashboard_stats(db: AsyncSession = Depends(get_db)):
    room_stats = await get_dashboard_stats(db)
    today = await get_today_stats(db)
    pending_alerts = await get_pending_alert_count(db)
    return {**room_stats, **today, "pending_alerts": pending_alerts}
@router.get("/revenue-trend",
            summary="?7?????",
            description="????7???????? GROUP BY ??")
async def revenue_trend(db: AsyncSession = Depends(get_db)):
    from sqlalchemy import select, func
    from app.models.models import Booking, BookingStatus
    from datetime import datetime, timezone, timedelta
    from collections import defaultdict

    today = datetime.now(timezone(timedelta(hours=8))).date()
    start_date = today - timedelta(days=6)

    result = await db.execute(
        select(
            func.date(Booking.check_in_time).label("d"),
            func.coalesce(func.sum(Booking.total_price), 0)
        ).where(
            func.date(Booking.check_in_time) >= start_date,
            func.date(Booking.check_in_time) <= today,
            Booking.status == BookingStatus.CHECKED_IN
        ).group_by(func.date(Booking.check_in_time))
    )
    daily = defaultdict(float, {str(row.d): float(row[1]) for row in result})

    days = []
    revenues = []
    for i in range(7):
        date = today - timedelta(days=6 - i)
        days.append(date.strftime("%m/%d"))
        revenues.append(daily.get(str(date), 0.0))

    return {"days": days, "revenues": revenues}
