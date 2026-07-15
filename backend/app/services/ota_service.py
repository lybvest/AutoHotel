"""OTA 平台对接服务（接口预留，实际对接需平台 API 权限）"""
import httpx
from datetime import datetime, timezone, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.models.models import OTAPlatform, OTASyncLog

class OTABaseAdapter:
    """OTA 平台适配器基类"""
    platform_name: str = ""

    def __init__(self, api_url: str, api_key: str, api_secret: str, hotel_id: str = ""):
        self.api_url = api_url
        self.api_key = api_key
        self.api_secret = api_secret
        self.hotel_id = hotel_id

    async def pull_orders(self, start_date: str, end_date: str) -> list[dict]:
        """拉取订单列表 -> [{platform_order_id, guest_name, guest_phone, room_type, check_in, check_out, price, status}]"""
        raise NotImplementedError

    async def push_room_status(self, room_number: str, status: str, date: str):
        """推送房态到平台"""
        raise NotImplementedError

    async def push_price(self, room_type_code: str, price: float, date: str):
        """推送价格"""
        raise NotImplementedError

class MeituanAdapter(OTABaseAdapter):
    platform_name = "meituan"

    async def pull_orders(self, start_date: str, end_date: str) -> list[dict]:
        # TODO: 对接美团酒店/民宿 API
        # 接口文档: https://openapi.meituan.com
        return []

    async def push_room_status(self, room_number: str, status: str, date: str):
        pass

    async def push_price(self, room_type_code: str, price: float, date: str):
        pass

class FliggyAdapter(OTABaseAdapter):
    platform_name = "fliggy"

    async def pull_orders(self, start_date: str, end_date: str) -> list[dict]:
        # TODO: 对接飞猪酒店 API
        return []

    async def push_room_status(self, room_number: str, status: str, date: str):
        pass

    async def push_price(self, room_type_code: str, price: float, date: str):
        pass

class CtripAdapter(OTABaseAdapter):
    platform_name = "ctrip"

    async def pull_orders(self, start_date: str, end_date: str) -> list[dict]:
        # TODO: 对接携程酒店 API
        return []

    async def push_room_status(self, room_number: str, status: str, date: str):
        pass

    async def push_price(self, room_type_code: str, price: float, date: str):
        pass

# ── 同步调度 ──

ADAPTERS = {
    "meituan": MeituanAdapter,
    "fliggy": FliggyAdapter,
    "ctrip": CtripAdapter,
}

async def sync_all_platforms(db: AsyncSession):
    """同步所有已启用的 OTA 平台"""
    from sqlalchemy import select
    result = await db.execute(select(OTAPlatform).where(OTAPlatform.is_enabled == True))
    platforms = result.scalars().all()
    results = []
    for p in platforms:
        adapter_cls = ADAPTERS.get(p.name.lower())
        if not adapter_cls:
            continue
        adapter = adapter_cls(p.api_url, p.api_key, p.api_secret, p.hotel_id)
        try:
            orders = await adapter.pull_orders(
                datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d"),
                datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
            )
            # 自动创建订单
            for order in orders:
                await _process_ota_order(db, order, p.name)
            log = OTASyncLog(platform_name=p.name, action="pull_orders",
                             status="success", detail=f"同步 {len(orders)} 条订单")
        except Exception as e:
            log = OTASyncLog(platform_name=p.name, action="pull_orders",
                             status="failed", detail=str(e))
        db.add(log)
        results.append({"platform": p.name, "orders": len(orders) if 'orders' in dir() else 0})
    await db.commit()
    return results

async def _process_ota_order(db: AsyncSession, order: dict, platform: str):
    """处理 OTA 订单，创建本地订单"""
    # TODO: 根据房型自动分配房间，创建 Booking
    pass
