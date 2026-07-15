"""价格策略引擎"""
from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import PriceRule, RoomType

async def calculate_price(db: AsyncSession, room_type_id: str, check_in: datetime,
                           check_out: datetime, booking_date: datetime | None = None) -> dict:
    """计算最终价格，返回 {base_price, final_price, applied_rules, adjustment}"""
    # 获取房型基础价
    result = await db.execute(select(RoomType).where(RoomType.id == room_type_id))
    rt = result.scalar_one_or_none()
    base_price = rt.base_price if rt else 0

    if not booking_date:
        booking_date = datetime.now(timezone(timedelta(hours=8)))

    # 获取所有生效的价格规则
    result = await db.execute(
        select(PriceRule).where(
            PriceRule.is_active == True,
            (PriceRule.room_type_id == room_type_id) | (PriceRule.room_type_id == None)
        ).order_by(PriceRule.priority.desc())
    )
    rules = result.scalars().all()

    final_price = base_price
    applied = []
    total_adjustment = 0.0

    for rule in rules:
        match = False
        adjustment = 0.0

        if rule.rule_type == "weekend":
            dow = check_in.weekday()  # 0=Mon, 5=Sat, 6=Sun
            if dow >= 5:
                match = True
        elif rule.rule_type == "weekday":
            if check_in.weekday() < 5:
                match = True
        elif rule.rule_type == "long_stay":
            nights = (check_out - check_in).days
            if nights >= rule.min_stay_nights:
                match = True
        elif rule.rule_type == "early_bird":
            days_ahead = (check_in - booking_date).days
            if days_ahead >= rule.advance_days:
                match = True

        if match:
            if rule.adjustment_type == "percent":
                adjustment = base_price * rule.adjustment / 100
            else:
                adjustment = rule.adjustment
            final_price += adjustment
            total_adjustment += adjustment
            applied.append({"rule": rule.name, "adjustment": adjustment})

    return {
        "base_price": base_price,
        "final_price": round(final_price, 2),
        "total_adjustment": round(total_adjustment, 2),
        "applied_rules": applied,
    }

async def get_rules(db: AsyncSession):
    result = await db.execute(select(PriceRule).order_by(PriceRule.priority.desc()))
    return result.scalars().all()

async def create_rule(db: AsyncSession, data: dict) -> PriceRule:
    rule = PriceRule(**data)
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    return rule
