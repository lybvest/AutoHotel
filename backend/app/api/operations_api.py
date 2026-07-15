"""运营管理 API：价格策略、押金、维修工单"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from app.core.database import get_db
from app.services import price_service, deposit_service, maintenance_service

router = APIRouter(prefix="/api/operations", tags=["运营管理"])

# ── 价格策略 ──

class PriceRuleCreate(BaseModel):
    room_type_id: str | None = None
    name: str
    rule_type: str  # weekday/weekend/holiday/long_stay/early_bird
    adjustment: float = 0.0
    adjustment_type: str = "percent"
    min_stay_nights: int = 0
    advance_days: int = 0
    priority: int = 0

@router.get("/price-rules")
async def get_rules(db: AsyncSession = Depends(get_db)):
    return await price_service.get_rules(db)

@router.post("/price-rules")
async def create_rule(data: PriceRuleCreate, db: AsyncSession = Depends(get_db)):
    return await price_service.create_rule(db, data.model_dump())

@router.get("/calculate-price")
async def calc_price(room_type_id: str, check_in: str, check_out: str, db: AsyncSession = Depends(get_db)):
    from datetime import datetime
    ci = datetime.fromisoformat(check_in)
    co = datetime.fromisoformat(check_out)
    return await price_service.calculate_price(db, room_type_id, ci, co)

# ── 押金 ──

class DepositRequest(BaseModel):
    booking_id: str
    amount: float
    reason: str = ""

@router.get("/deposit/{booking_id}")
async def get_deposit(booking_id: str, db: AsyncSession = Depends(get_db)):
    balance = await deposit_service.get_deposit_balance(db, booking_id)
    history = await deposit_service.get_deposit_history(db, booking_id)
    return {"balance": balance, "history": history}

@router.post("/deposit/charge")
async def charge(data: DepositRequest, db: AsyncSession = Depends(get_db)):
    return await deposit_service.charge_deposit(db, data.booking_id, data.amount, reason=data.reason)

@router.post("/deposit/deduct")
async def deduct(data: DepositRequest, db: AsyncSession = Depends(get_db)):
    return await deposit_service.deduct_deposit(db, data.booking_id, data.amount, reason=data.reason)


@router.put("/price-rules/{rule_id}")
async def update_rule(rule_id: str, data: PriceRuleCreate, db: AsyncSession = Depends(get_db)):
    from sqlalchemy import update, select
    from app.models.models import PriceRule
    result = await db.execute(select(PriceRule).where(PriceRule.id == rule_id))
    rule = result.scalar_one_or_none()
    if not rule:
        raise HTTPException(404, "策略不存在")
    for k, v in data.model_dump().items():
        setattr(rule, k, v)
    await db.commit()
    await db.refresh(rule)
    return rule

@router.delete("/price-rules/{rule_id}")
async def delete_rule(rule_id: str, db: AsyncSession = Depends(get_db)):
    from sqlalchemy import delete
    from app.models.models import PriceRule
    await db.execute(delete(PriceRule).where(PriceRule.id == rule_id))
    await db.commit()
    return {"message": "已删除"}

# ── 维修工单 ──

class MaintenanceCreate(BaseModel):
    room_id: str
    issue: str
    reporter: str = ""

@router.get("/maintenance")
async def get_orders(status: str | None = Query(None), db: AsyncSession = Depends(get_db)):
    return await maintenance_service.get_orders(db, status)

@router.post("/maintenance")
async def create_order(data: MaintenanceCreate, db: AsyncSession = Depends(get_db)):
    return await maintenance_service.create_order(db, data.room_id, data.issue, data.reporter)

@router.post("/maintenance/{order_id}/start")
async def start_order(order_id: str, assigned_to: str = Query(""), db: AsyncSession = Depends(get_db)):
    await maintenance_service.start_maintenance(db, order_id, assigned_to)
    return {"message": "维修已开始"}

@router.post("/maintenance/{order_id}/complete")
async def complete_order(order_id: str, cost: float = 0, remark: str = "", db: AsyncSession = Depends(get_db)):
    await maintenance_service.complete_maintenance(db, order_id, cost, remark)
    return {"message": "维修完成"}

@router.post("/maintenance/{order_id}/verify")
async def verify_order(order_id: str, db: AsyncSession = Depends(get_db)):
    await maintenance_service.verify_maintenance(db, order_id)
    return {"message": "维修已验收，房间已归位"}
