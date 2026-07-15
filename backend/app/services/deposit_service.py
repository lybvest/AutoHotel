"""押金管理服务"""
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import DepositRecord, Booking

async def get_deposit_balance(db: AsyncSession, booking_id: str) -> float:
    result = await db.execute(
        select(func.coalesce(func.sum(DepositRecord.amount), 0))
        .where(DepositRecord.booking_id == booking_id)
    )
    return result.scalar() or 0

async def charge_deposit(db: AsyncSession, booking_id: str, amount: float,
                          operator: str = "system", reason: str = "入住押金") -> DepositRecord:
    record = DepositRecord(booking_id=booking_id, amount=amount,
                           record_type="charge", reason=reason, operator=operator)
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record

async def refund_deposit(db: AsyncSession, booking_id: str, amount: float,
                          operator: str = "system") -> DepositRecord:
    record = DepositRecord(booking_id=booking_id, amount=-amount,
                           record_type="refund", reason="退还押金", operator=operator)
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record

async def deduct_deposit(db: AsyncSession, booking_id: str, amount: float,
                          reason: str, operator: str = "system") -> DepositRecord:
    record = DepositRecord(booking_id=booking_id, amount=-amount,
                           record_type="deduct", reason=reason, operator=operator)
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record

async def get_deposit_history(db: AsyncSession, booking_id: str):
    result = await db.execute(
        select(DepositRecord).where(DepositRecord.booking_id == booking_id)
        .order_by(DepositRecord.created_at.desc())
    )
    return result.scalars().all()
