"""清洁任务服务"""
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import (
    CleaningTask, CleaningTaskStatus, Room, RoomStatus, Booking, BookingStatus
)
from app.services.room_service import set_room_available

async def get_pending_tasks(db: AsyncSession):
    result = await db.execute(
        select(CleaningTask)
        .options(selectinload(CleaningTask.room).selectinload(Room.room_type))
        .where(CleaningTask.status.in_([CleaningTaskStatus.PENDING, CleaningTaskStatus.IN_PROGRESS]))
        .order_by(CleaningTask.created_at)
    )
    return result.scalars().all()

async def get_all_tasks(db: AsyncSession, limit: int = 50):
    result = await db.execute(
        select(CleaningTask)
        .options(selectinload(CleaningTask.room).selectinload(Room.room_type))
        .order_by(CleaningTask.created_at.desc())
        .limit(limit)
    )
    return result.scalars().all()

async def start_cleaning(db: AsyncSession, task_id: str, cleaner: str):
    await db.execute(update(CleaningTask).where(CleaningTask.id == task_id).values(
        status=CleaningTaskStatus.IN_PROGRESS,
        assigned_to=cleaner, started_at=datetime.now(timezone(timedelta(hours=8)))
    ))
    await db.commit()

async def complete_cleaning(db: AsyncSession, task_id: str, photo_path: str = "", remark: str = ""):
    task = await db.execute(
        select(CleaningTask).options(selectinload(CleaningTask.room))
        .where(CleaningTask.id == task_id)
    )
    task = task.scalar_one_or_none()
    if not task: raise ValueError("任务不存在")

    task.status = CleaningTaskStatus.COMPLETED
    task.completed_at = datetime.now(timezone(timedelta(hours=8)))
    task.photo_path = photo_path
    task.remark = remark

    await set_room_available(db, task.room_id)

    # 通知清洁完成
    room_number = task.room.room_number if task.room else "未知"
    from app.services.notification_service import notify_cleaning_complete
    cleaner_name = task.assigned_to or "清洁员"
    await notify_cleaning_complete(room_number, cleaner_name)

    await db.commit()
    return task

async def generate_cleaning_for_checkout(db: AsyncSession, booking_id: str):
    from app.services.booking_service import get_booking
    booking = await get_booking(db, booking_id)
    if not booking or booking.status != BookingStatus.CHECKED_OUT:
        raise ValueError("订单未退房")
    existing = await db.execute(
        select(CleaningTask).where(CleaningTask.booking_id == booking_id)
    )
    if existing.scalar_one_or_none():
        return None
    task = CleaningTask(room_id=booking.room_id, booking_id=booking_id,
                        status=CleaningTaskStatus.PENDING)
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task
