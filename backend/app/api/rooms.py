"""房间管理 API"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from app.core.database import get_db
from app.api.auth import require_auth
from app.schemas.schemas import RoomCreate, RoomUpdate, RoomOut, RoomTypeCreate, RoomTypeOut, APIResponse
from app.services import room_service
from app.models.models import RoomType

router = APIRouter(prefix="/api/rooms", tags=["房间管理"])

@router.get("/types", response_model=list[RoomTypeOut],
            summary="????",
            description="????????????????")
async def list_room_types(db: AsyncSession = Depends(get_db)):
    return await room_service.get_room_types(db)

@router.post("/types", response_model=RoomTypeOut)
async def create_room_type(data: RoomTypeCreate, db: AsyncSession = Depends(get_db),
                               user=Depends(require_auth)):
    return await room_service.create_room_type(db, data.model_dump())

@router.put("/types/{type_id}", response_model=RoomTypeOut)
async def update_room_type(type_id: str, data: RoomTypeCreate, db: AsyncSession = Depends(get_db),
                               user=Depends(require_auth)):
    result = await db.execute(select(RoomType).where(RoomType.id == type_id))
    rt = result.scalar_one_or_none()
    if not rt:
        raise HTTPException(404, "房型不存在")
    for k, v in data.model_dump().items():
        setattr(rt, k, v)
    await db.commit()
    await db.refresh(rt)
    return rt

@router.delete("/types/{type_id}")
async def delete_room_type(type_id: str, db: AsyncSession = Depends(get_db),
                              user=Depends(require_auth)):
    from app.models.models import Room
    room_count = await db.execute(select(Room).where(Room.room_type_id == type_id))
    if room_count.scalars().first():
        raise HTTPException(400, "该房型下还有房间，请先删除或转移房间")
    await db.execute(delete(RoomType).where(RoomType.id == type_id))
    await db.commit()
    return APIResponse(message="房型已删除")

@router.get("", response_model=list[RoomOut],
            summary="??????",
            description="???????????????(??200?)")
async def list_rooms(
    floor: int | None = Query(None), status: str | None = Query(None),
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db)
):
    return await room_service.get_rooms(db, floor, status, limit, offset)

@router.post("", response_model=RoomOut)
async def create_room(data: RoomCreate, db: AsyncSession = Depends(get_db),
                         user=Depends(require_auth)):
    existing = await room_service.get_room_by_number(db, data.room_number)
    if existing:
        raise HTTPException(400, "房间号已存在")
    return await room_service.create_room(db, data.model_dump())

@router.get("/{room_id}", response_model=RoomOut,
            summary="????",
            description="???????????????????????")
async def get_room_detail(room_id: str, db: AsyncSession = Depends(get_db)):
    room = await room_service.get_room(db, room_id)
    if not room:
        raise HTTPException(404, "房间不存在")
    return room

@router.put("/{room_id}")
async def update_room(room_id: str, data: RoomUpdate, db: AsyncSession = Depends(get_db),
                         user=Depends(require_auth)):
    room = await room_service.get_room(db, room_id)
    if not room:
        raise HTTPException(404, "房间不存在")
    await room_service.update_room(db, room_id, data.model_dump(exclude_unset=True))
    return APIResponse(message="房间更新成功")

@router.post("/{room_id}/set-dirty")
async def set_room_dirty(room_id: str, db: AsyncSession = Depends(get_db),
                            user=Depends(require_auth)):
    await room_service.set_room_dirty(db, room_id)
    return APIResponse(message="房间已标记为脏房")

@router.delete("/{room_id}")
async def delete_room(room_id: str, db: AsyncSession = Depends(get_db),
                         user=Depends(require_auth)):
    try:
        ok = await room_service.delete_room(db, room_id)
        if not ok:
            raise HTTPException(404, "房间不存在")
        return APIResponse(message="房间已删除")
    except ValueError as e:
        raise HTTPException(400, str(e))
