"""智能选房服务"""
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Room, RoomType, RoomStatus, Booking, BookingStatus, Guest

async def smart_room_recommend(db: AsyncSession, guest_id_card: str | None = None,
                                preferred_floor: int | None = None,
                                room_type_code: str | None = None) -> list[dict]:
    """智能推荐房间，返回排序后的推荐列表"""

    # 1. 获取所有空闲房
    q = select(Room).where(Room.status == RoomStatus.AVAILABLE)
    if preferred_floor:
        q = q.where(Room.floor == preferred_floor)
    result = await db.execute(q)
    available = list(result.scalars().all())

    if not available:
        # 没有空闲房，把脏房也列出来作为备选
        result = await db.execute(
            select(Room).where(Room.status.in_([RoomStatus.DIRTY, RoomStatus.AVAILABLE]))
        )
        available = list(result.scalars().all())

    if not available:
        return []

    # 2. 获取各楼层入住率
    occupied_stats = await db.execute(
        select(Room.floor, func.count(Room.id).label("cnt"))
        .where(Room.status == RoomStatus.OCCUPIED)
        .group_by(Room.floor)
    )
    floor_occ = {row.floor: row.cnt for row in occupied_stats}

    # 3. 获取房型信息
    result = await db.execute(select(RoomType))
    type_map = {rt.id: rt for rt in result.scalars().all()}

    # 4. 客人历史偏好
    history_floor = None
    if guest_id_card:
        guest_result = await db.execute(
            select(Guest).where(Guest.id_card_number == guest_id_card)
        )
        guest = guest_result.scalar_one_or_none()
        if guest:
            # 查历史入住楼层偏好
            hist = await db.execute(
                select(Room.floor, func.count(Room.id).label("cnt"))
                .join(Booking, Booking.room_id == Room.id)
                .where(Booking.guest_id == guest.id, Booking.status == BookingStatus.CHECKED_OUT)
                .group_by(Room.floor)
                .order_by(func.count(Room.id).desc())
            )
            hist_rows = hist.all()
            if hist_rows:
                history_floor = hist_rows[0].floor

    # 5. 评分排序
    def score(room: Room) -> float:
        s = 0.0

        # 房型匹配加分
        if room_type_code:
            rt = type_map.get(room.room_type_id)
            if rt and rt.code == room_type_code:
                s += 100

        # 空闲房加分
        if room.status == RoomStatus.AVAILABLE:
            s += 50

        # 低入住率楼层加分
        occ = floor_occ.get(room.floor, 0)
        s += (10 - occ) * 2  # 越空加分越多

        # 客人历史偏好楼层加分
        if history_floor and room.floor == history_floor:
            s += 30

        # 低楼层优先（方便）
        s += (6 - room.floor) * 1

        # 房间号小优先（靠近电梯）
        room_num = int(room.room_number)
        s += max(0, 10 - (room_num % 100))

        return s

    ranked = sorted(available, key=score, reverse=True)

    return [{
        "room_id": r.id,
        "room_number": r.room_number,
        "floor": r.floor,
        "status": r.status.value if hasattr(r.status, 'value') else str(r.status),
        "room_type_name": room_type_map[r.room_type_id].name if r.room_type_id in room_type_map else "",
        "room_type_code": room_type_map[r.room_type_id].code if r.room_type_id in room_type_map else "",
        "base_price": room_type_map[r.room_type_id].base_price if r.room_type_id in room_type_map else 0,
        "score": round(score(r), 1),
        "is_dirty": r.status == RoomStatus.DIRTY,
    } for r in ranked[:10]]
