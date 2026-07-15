"""定时报表服务"""
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Booking, BookingStatus, Room, RoomStatus
from app.services.notification_service import send_wechat_message, send_feishu_message

async def generate_daily_report(db: AsyncSession) -> str:
    """生成每日营业报表文本"""
    today = datetime.now(timezone(timedelta(hours=8))).date()
    yesterday = today - timedelta(days=1)

    checkins = await db.execute(
        select(func.count(Booking.id)).where(
            func.date(Booking.check_in_time) == yesterday,
            Booking.status == BookingStatus.CHECKED_IN
        ))
    checkouts = await db.execute(
        select(func.count(Booking.id)).where(
            func.date(Booking.check_out_time) == yesterday,
            Booking.status == BookingStatus.CHECKED_OUT
        ))
    revenue = await db.execute(
        select(func.coalesce(func.sum(Booking.total_price), 0)).where(
            func.date(Booking.check_in_time) == yesterday,
            Booking.status == BookingStatus.CHECKED_IN
        ))
    total = await db.execute(select(func.count(Room.id)))
    occupied = await db.execute(
        select(func.count(Room.id)).where(Room.status == RoomStatus.OCCUPIED))
    dirty = await db.execute(
        select(func.count(Room.id)).where(Room.status == RoomStatus.DIRTY))

    ci = checkins.scalar() or 0
    co = checkouts.scalar() or 0
    rev = revenue.scalar() or 0
    tot = total.scalar() or 0
    occ = occupied.scalar() or 0
    drt = dirty.scalar() or 0
    avail = tot - occ - drt

    report = f"""📊 AutoHotel 营业日报 ({yesterday.strftime('%Y-%m-%d')})
━━━━━━━━━━━━━━━━━━
📥 昨日入住: {ci} 间
📤 昨日退房: {co} 间
💰 昨日收入: ¥{rev:,.0f}

🏨 当前房态:
  已入住: {occ}/{tot}
  空闲: {avail}
  脏房: {drt}
  入住率: {(occ / tot * 100) if tot > 0 else 0:.1f}%
━━━━━━━━━━━━━━━━━━
🕐 自动生成于 {datetime.now(timezone(timedelta(hours=8))).strftime('%H:%M')}
"""
    return report

async def push_daily_report(db: AsyncSession):
    """推送日报到微信/飞书"""
    report = await generate_daily_report(db)
    await send_wechat_message(report)
    await send_feishu_message(report)
    return report
