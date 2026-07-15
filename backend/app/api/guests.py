"""客人管理 API"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.schemas.schemas import GuestCreate, GuestOut, APIResponse
from app.services import guest_service

router = APIRouter(prefix="/api/guests", tags=["客人管理"])

@router.get("", response_model=list[GuestOut])
async def search_guests(keyword: str = Query(""), db: AsyncSession = Depends(get_db)):
    if not keyword:
        return []
    return await guest_service.search_guests(db, keyword)

@router.get("/{guest_id}", response_model=GuestOut)
async def get_guest(guest_id: str, db: AsyncSession = Depends(get_db)):
    guest = await guest_service.get_guest(db, guest_id)
    if not guest:
        raise HTTPException(404, "客人不存在")
    return guest

@router.get("/id-card/{id_card}", response_model=GuestOut)
async def get_guest_by_id_card(id_card: str, db: AsyncSession = Depends(get_db)):
    guest = await guest_service.get_guest_by_id_card(db, id_card)
    if not guest:
        raise HTTPException(404, "客人不存在")
    return guest

@router.post("/blacklist/{guest_id}")
async def add_blacklist(guest_id: str, reason: str = "", db: AsyncSession = Depends(get_db)):
    await guest_service.set_blacklist(db, guest_id, reason)
    return APIResponse(message="已加入黑名单")
@router.put("/{guest_id}")
async def update_guest(guest_id: str, data: dict, db: AsyncSession = Depends(get_db)):
    guest = await guest_service.get_guest(db, guest_id)
    if not guest:
        raise HTTPException(404, "客人不存在")
    update_data = {}
    for field in ['is_blacklisted', 'blacklist_reason', 'phone', 'name']:
        if field in data:
            update_data[field] = data[field]
    if update_data:
        await guest_service.update_guest(db, guest_id, update_data)
    return APIResponse(message="更新成功")
