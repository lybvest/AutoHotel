"""OTA 自动分房 + 价格日历 API"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from app.core.database import get_db
from app.services.ota_engine import auto_assign_ota_order, get_room_type_availability, RoomAssignStrategy

router = APIRouter(prefix="/api/ota", tags=["OTA管理"])

class OTAOrderRequest(BaseModel):
    platform_order_id: str
    platform: str = "meituan"
    guest_name: str
    guest_phone: str = ""
    guest_id_card: str = ""
    room_type_code: str = ""
    check_in: str
    check_out: str
    price: float = 0.0

@router.post("/auto-assign")
async def auto_assign(data: OTAOrderRequest, db: AsyncSession = Depends(get_db)):
    booking = await auto_assign_ota_order(db, data.model_dump())
    if not booking:
        raise HTTPException(400, "无可用房间，自动分房失败")
    return {"message": "自动分房成功", "booking_no": booking.booking_no, "room_number": booking.room.room_number}

@router.get("/availability")
async def room_availability(date: str = "", room_type_id: str = "", db: AsyncSession = Depends(get_db)):
    return await get_room_type_availability(db, date, room_type_id or None)

@router.get("/strategies")
async def list_strategies():
    return {
        "strategies": [
            {"name": "by_room_type", "description": "按房型匹配：优先同楼层低楼层、同房型空闲房"},
            {"name": "by_price_range", "description": "按价格区间匹配"},
            {"name": "any_available", "description": "任意空闲房，优先指定楼层"},
            {"name": "least_used_floor", "description": "选择入住率最低楼层的空闲房"},
        ]
    }
