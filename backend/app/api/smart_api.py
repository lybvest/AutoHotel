"""智能选房 API"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.services.smart_assign import smart_room_recommend

router = APIRouter(prefix="/api/smart", tags=["智能推荐"])

@router.get("/recommend-rooms")
async def recommend_rooms(
    guest_id_card: str | None = Query(None),
    preferred_floor: int | None = Query(None),
    room_type_code: str | None = Query(None),
    db: AsyncSession = Depends(get_db)
):
    return await smart_room_recommend(db, guest_id_card, preferred_floor, room_type_code)
