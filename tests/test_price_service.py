"""??????????"""
import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.services import price_service
from app.models.models import PriceRule, RoomType


def now_plus(days: int = 0) -> datetime:
    return datetime.now(timezone(timedelta(hours=8))) + timedelta(days=days)


def next_weekend() -> datetime:
    """???????"""
    now = datetime.now(timezone(timedelta(hours=8)))
    days_until_sat = (5 - now.weekday()) % 7
    if days_until_sat == 0:
        days_until_sat = 7
    return now + timedelta(days=days_until_sat)


def next_weekday() -> datetime:
    """???????"""
    now = datetime.now(timezone(timedelta(hours=8)))
    days_until_mon = (0 - now.weekday()) % 7
    if days_until_mon == 0:
        days_until_mon = 7
    return now + timedelta(days=days_until_mon)


class TestPriceCalculation:
    async def test_base_price_no_rules(self, db_session: AsyncSession):
        """??????????"""
        rt = RoomType(id="rt1", name="????", code="TEST", base_price=200)
        db_session.add(rt)
        await db_session.commit()

        check_in = now_plus(1)
        check_out = now_plus(3)
        result = await price_service.calculate_price(
            db_session, "rt1", check_in, check_out
        )
        assert result["base_price"] == 200
        assert result["final_price"] == 200
        assert result["total_adjustment"] == 0

    async def test_weekend_surcharge(self, db_session: AsyncSession):
        """????"""
        rt = RoomType(id="rt1", name="????", code="TEST", base_price=200)
        db_session.add(rt)
        rule = PriceRule(
            name="????20%",
            rule_type="weekend",
            adjustment=20,
            adjustment_type="percent",
            priority=10,
        )
        db_session.add(rule)
        await db_session.commit()

        saturday = next_weekend()
        result = await price_service.calculate_price(
            db_session, "rt1", saturday, saturday + timedelta(days=1)
        )
        assert result["base_price"] == 200
        assert result["final_price"] == 240
        assert len(result["applied_rules"]) == 1

    async def test_weekday_no_surcharge(self, db_session: AsyncSession):
        """?????"""
        rt = RoomType(id="rt1", name="????", code="TEST", base_price=200)
        db_session.add(rt)
        rule = PriceRule(
            name="????20%",
            rule_type="weekend",
            adjustment=20,
            adjustment_type="percent",
            priority=10,
        )
        db_session.add(rule)
        await db_session.commit()

        monday = next_weekday()
        result = await price_service.calculate_price(
            db_session, "rt1", monday, monday + timedelta(days=1)
        )
        assert result["final_price"] == 200

    async def test_long_stay_discount(self, db_session: AsyncSession):
        """????"""
        rt = RoomType(id="rt1", name="????", code="TEST", base_price=200)
        db_session.add(rt)
        rule = PriceRule(
            name="??3?9?",
            rule_type="long_stay",
            adjustment=-10,
            adjustment_type="percent",
            min_stay_nights=3,
            priority=5,
        )
        db_session.add(rule)
        await db_session.commit()

        check_in = now_plus(1)
        check_out = now_plus(5)  # 4?
        result = await price_service.calculate_price(
            db_session, "rt1", check_in, check_out
        )
        assert result["final_price"] == 180

    async def test_early_bird_discount(self, db_session: AsyncSession):
        """????"""
        rt = RoomType(id="rt1", name="????", code="TEST", base_price=200)
        db_session.add(rt)
        rule = PriceRule(
            name="??7?85?",
            rule_type="early_bird",
            adjustment=-15,
            adjustment_type="percent",
            advance_days=7,
            priority=5,
        )
        db_session.add(rule)
        await db_session.commit()

        check_in = now_plus(10)  # 10????
        booking_date = now_plus(0)  # ????
        result = await price_service.calculate_price(
            db_session, "rt1", check_in, check_in + timedelta(days=1),
            booking_date=booking_date,
        )
        assert result["final_price"] == 170

    async def test_multiple_rules(self, db_session: AsyncSession):
        """??????"""
        rt = RoomType(id="rt1", name="????", code="TEST", base_price=200)
        db_session.add(rt)
        db_session.add(PriceRule(
            name="????20%", rule_type="weekend", adjustment=20,
            adjustment_type="percent", priority=10
        ))
        db_session.add(PriceRule(
            name="??3?9?", rule_type="long_stay", adjustment=-10,
            adjustment_type="percent", min_stay_nights=3, priority=5
        ))
        await db_session.commit()

        saturday = next_weekend()
        result = await price_service.calculate_price(
            db_session, "rt1", saturday, saturday + timedelta(days=5)
        )
        # 各规则基于基础价200计算: 周末+20% = +40, 连住-10% = -20, 合计 220
        assert result["final_price"] == 220
        assert len(result["applied_rules"]) == 2
