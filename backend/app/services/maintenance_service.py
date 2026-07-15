"""维修工单服务"""
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import MaintenanceOrder, Room, RoomStatus

async def get_orders(db: AsyncSession, status: str | None = None):
    from sqlalchemy.orm import selectinload
    q = select(MaintenanceOrder).options(selectinload(MaintenanceOrder.room))
    if status:
        q = q.where(MaintenanceOrder.status == status)
    q = q.order_by(MaintenanceOrder.created_at.desc())
    result = await db.execute(q)
    return result.scalars().all()

async def create_order(db: AsyncSession, room_id: str, issue: str, reporter: str = "") -> MaintenanceOrder:
    order = MaintenanceOrder(room_id=room_id, issue=issue, reporter=reporter)
    db.add(order)
    await db.execute(update(Room).where(Room.id == room_id).values(status=RoomStatus.MAINTENANCE))
    await db.commit()
    await db.refresh(order)
    return order

async def start_maintenance(db: AsyncSession, order_id: str, assigned_to: str):
    await db.execute(update(MaintenanceOrder).where(MaintenanceOrder.id == order_id).values(
        status="in_progress", assigned_to=assigned_to, started_at=datetime.now(timezone(timedelta(hours=8)))
    ))
    await db.commit()

async def complete_maintenance(db: AsyncSession, order_id: str, cost: float = 0, remark: str = ""):
    await db.execute(update(MaintenanceOrder).where(MaintenanceOrder.id == order_id).values(
        status="completed", completed_at=datetime.now(timezone(timedelta(hours=8))), cost=cost, remark=remark
    ))
    await db.commit()

async def verify_maintenance(db: AsyncSession, order_id: str):
    order = await db.execute(select(MaintenanceOrder).where(MaintenanceOrder.id == order_id))
    order = order.scalar_one_or_none()
    if not order: raise ValueError("工单不存在")
    order.status = "verified"
    order.verified_at = datetime.now(timezone(timedelta(hours=8)))
    await db.execute(update(Room).where(Room.id == order.room_id).values(status=RoomStatus.AVAILABLE))
    await db.commit()
