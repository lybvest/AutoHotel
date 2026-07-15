"""房间管理服务"""
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, update, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Room, RoomType, RoomStatus

async def get_rooms(db: AsyncSession, floor: int | None = None, status: str | None = None,
                    limit: int = 200, offset: int = 0):
    q = select(Room).options(selectinload(Room.room_type))
    if floor is not None:
        q = q.where(Room.floor == floor)
    if status:
        try:
            room_status = RoomStatus(status)
            q = q.where(Room.status == room_status)
        except ValueError:
            pass
    q = q.order_by(Room.room_number).limit(limit).offset(offset)
    result = await db.execute(q)
    return result.scalars().all()

async def get_room(db: AsyncSession, room_id: str):
    result = await db.execute(
        select(Room).options(selectinload(Room.room_type)).where(Room.id == room_id)
    )
    return result.scalar_one_or_none()

async def get_room_by_number(db: AsyncSession, room_number: str):
    result = await db.execute(select(Room).where(Room.room_number == room_number))
    return result.scalar_one_or_none()

async def create_room(db: AsyncSession, data: dict) -> Room:
    room = Room(**data)
    db.add(room)
    await db.commit()
    await db.refresh(room)
    # 重新加载以填充 room_type 关联
    return await get_room(db, room.id)

async def update_room(db: AsyncSession, room_id: str, data: dict):
    # ?????????????? Room
    status_change_reason = data.pop("status_change_reason", None)
    old_status = None

    status_val = data.get("status")
    if status_val and isinstance(status_val, str):
        try:
            data["status"] = RoomStatus(status_val)
        except ValueError:
            del data["status"]

    # ??????????????????
    if "status" in data:
        room = await get_room(db, room_id)
        if room:
            old_status = room.status.value if hasattr(room.status, "value") else str(room.status)
            # ???? status_since?????????
            if "status_since" not in data:
                data["status_since"] = datetime.now(timezone(timedelta(hours=8)))
        # Only clear status_until for AVAILABLE/DIRTY (they have no end time)
        # MAINTENANCE and RESERVED keep their user-set status_until
        new_status = data["status"]
        if new_status in (RoomStatus.AVAILABLE, RoomStatus.DIRTY):
            if "status_until" not in data:
                data["status_until"] = None

    # Parse datetime strings, convert to local time (Asia/Shanghai)
    for key in ("status_since", "status_until"):
        if key in data and data[key] is not None and isinstance(data[key], str):
            try:
                dt_str = data[key]
                if "Z" in dt_str or "+" in dt_str:
                    # UTC timezone-aware string -> convert to local
                    dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
                    dt = dt.astimezone(timezone(timedelta(hours=8)))
                    data[key] = dt.replace(tzinfo=None)
                else:
                    # Naive string -> parse as local time
                    data[key] = datetime.fromisoformat(dt_str)
            except (ValueError, TypeError):
                del data[key]

    await db.execute(update(Room).where(Room.id == room_id).values(**data))
    await db.commit()

    # ???? + ????????
    if "status" in data and old_status:
        from app.services.audit_service import log_action
        new_status_str = data["status"].value if hasattr(data["status"], "value") else str(data["status"])
        detail = {
            "room_id": room_id,
            "old_status": old_status,
            "new_status": new_status_str,
            "reason": status_change_reason or "",
            "status_since": str(data.get("status_since", "")),
            "status_until": str(data.get("status_until", "")),
        }
        await log_action(db, "admin", "room_status_change", "room", room_id, detail)

        # ???????????????
        if data["status"] == RoomStatus.DIRTY:
            from app.models.models import CleaningTask, CleaningTaskStatus
            existing = await db.execute(
                select(CleaningTask).where(
                    CleaningTask.room_id == room_id,
                    CleaningTask.status.in_([CleaningTaskStatus.PENDING, CleaningTaskStatus.IN_PROGRESS])
                )
            )
            if not existing.scalar_one_or_none():
                task = CleaningTask(
                    room_id=room_id,
                    status=CleaningTaskStatus.PENDING,
                    remark=status_change_reason or "手动标记脏房"
                )
                db.add(task)
                await db.commit()
                await log_action(db, "admin", "cleaning_task_created", "cleaning_task", task.id,
                    {"room_id": room_id, "reason": status_change_reason or "手动标记脏房"})

        # ???????????????
        if data["status"] == RoomStatus.MAINTENANCE:
            from app.models.models import MaintenanceOrder
            issue = status_change_reason or "手动标记维修（原因待补充）"
            existing = await db.execute(
                select(MaintenanceOrder).where(
                    MaintenanceOrder.room_id == room_id,
                    MaintenanceOrder.status.in_(["pending", "in_progress"])
                )
            )
            if not existing.scalar_one_or_none():
                order = MaintenanceOrder(
                    room_id=room_id,
                    issue=issue,
                    reporter="admin"
                )
                db.add(order)
                await db.commit()
                await log_action(db, "admin", "maintenance_order_created", "maintenance_order", order.id,
                    {"room_id": room_id, "issue": issue})

# Simple in-memory cache for room types
_room_types_cache: dict = {"data": None, "ts": 0}

async def get_room_types(db: AsyncSession, ttl: int = 60):
    now = __import__("time").time()
    if _room_types_cache["data"] is not None and (now - _room_types_cache["ts"]) < ttl:
        return _room_types_cache["data"]
    result = await db.execute(select(RoomType).where(RoomType.is_active == True))
    data = result.scalars().all()
    _room_types_cache["data"] = data
    _room_types_cache["ts"] = now
    return data

async def create_room_type(db: AsyncSession, data: dict) -> RoomType:
    rt = RoomType(**data)
    db.add(rt)
    await db.commit()
    await db.refresh(rt)
    return rt

async def set_room_dirty(db: AsyncSession, room_id: str):
    await db.execute(update(Room).where(Room.id == room_id).values(
        status=RoomStatus.DIRTY
    ))
    await db.commit()

async def set_room_available(db: AsyncSession, room_id: str):
    await db.execute(update(Room).where(Room.id == room_id).values(
        status=RoomStatus.AVAILABLE, last_cleaned_at=datetime.now(timezone(timedelta(hours=8)))
    ))
    await db.commit()

async def get_dashboard_stats(db: AsyncSession) -> dict:
    result = await db.execute(
        select(Room.status, func.count(Room.id)).group_by(Room.status)
    )
    status_counts = {row.status: row[1] for row in result}
    return {
        "total_rooms": sum(status_counts.values()),
        "occupied_rooms": status_counts.get(RoomStatus.OCCUPIED, 0),
        "available_rooms": status_counts.get(RoomStatus.AVAILABLE, 0),
        "dirty_rooms": status_counts.get(RoomStatus.DIRTY, 0),
        "maintenance_rooms": status_counts.get(RoomStatus.MAINTENANCE, 0),
    }
async def delete_room(db: AsyncSession, room_id: str) -> bool:
    """删除房间，如果有活跃订单则拒绝"""
    from app.models.models import Booking, BookingStatus
    from sqlalchemy import delete as sqla_delete

    room = await get_room(db, room_id)
    if not room:
        return False

    # 检查是否有活跃订单
    result = await db.execute(
        select(Booking).where(
            Booking.room_id == room_id,
            Booking.status.in_([BookingStatus.CHECKED_IN, BookingStatus.CONFIRMED, BookingStatus.PENDING])
        )
    )
    if result.scalars().first():
        raise ValueError("该房间有活跃订单，无法删除。请先处理订单或将房间状态改为维修")

    await db.execute(sqla_delete(Room).where(Room.id == room_id))
    await db.commit()
    return True

