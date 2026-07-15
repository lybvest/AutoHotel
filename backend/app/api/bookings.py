"""订单/入住/退房 API"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.schemas.schemas import (
    BookingCreate, BookingOut, CheckInRequest, CheckOutRequest, APIResponse
)
from app.services import booking_service
from app.services.lock_service import assign_room_password, revoke_room_password
from app.services.notification_service import notify_cleaning_task

router = APIRouter(prefix="/api/bookings", tags=["订单管理"])

@router.get("", response_model=list[BookingOut],
            summary="????",
            description="????????????????????????50?")
async def list_bookings(
    status: str | None = Query(None), source: str | None = Query(None),
    limit: int = Query(50),
    db: AsyncSession = Depends(get_db)
):
    return await booking_service.get_bookings(db, status, source, limit)

@router.post("", response_model=BookingOut,
             summary="????",
             description="????????/OTA????????????????????????")
async def create_booking(data: BookingCreate, db: AsyncSession = Depends(get_db)):
    try:
        booking = await booking_service.create_booking(db, data.model_dump())
        return booking
    except ValueError as e:
        raise HTTPException(400, str(e))

@router.get("/{booking_id}", response_model=BookingOut)
async def get_booking(booking_id: str, db: AsyncSession = Depends(get_db)):
    booking = await booking_service.get_booking(db, booking_id)
    if not booking:
        raise HTTPException(404, "订单不存在")
    return booking

@router.post("/{booking_id}/check-in",
             summary="????",
             description="??????????????????????????/??/?????????")
async def check_in(booking_id: str, data: CheckInRequest, db: AsyncSession = Depends(get_db)):
    try:
        booking = await booking_service.check_in(db, booking_id, data.payment_method)
        try:
            password = await assign_room_password(
                db, booking.room_id,
                booking.expected_check_in, booking.expected_check_out
            )
            # Trigger FaceWorker to reload known faces
            try:
                import httpx
                async with httpx.AsyncClient() as client:
                    await client.post(
                        "http://localhost:8000/api/face-recognition/worker/reload",
                        timeout=3
                    )
            except Exception:
                pass
            return APIResponse(
                message=f"入住成功，门锁密码: {password}",
                data={"booking_id": booking.id, "password": password}
            )
        except Exception:
            return APIResponse(message="入住成功（门锁密码下发失败，请手动处理）")
    except ValueError as e:
        raise HTTPException(400, str(e))

@router.post("/{booking_id}/check-out",
             summary="????",
             description="???????????????????????")
async def check_out(booking_id: str, data: CheckOutRequest, db: AsyncSession = Depends(get_db)):
    try:
        booking = await booking_service.check_out(db, booking_id)
        try:
            await revoke_room_password(db, booking.room_id)
        except Exception:
            pass
        from app.services.room_service import get_room
        room = await get_room(db, booking.room_id)
        if room:
            await notify_cleaning_task(room.room_number, "")
        return APIResponse(message="退房成功，清洁任务已下发")
    except ValueError as e:
        raise HTTPException(400, str(e))

@router.post("/{booking_id}/no-show",
             summary="????",
             description="????????????No-Show????????????")
async def mark_no_show(booking_id: str, db: AsyncSession = Depends(get_db)):
    from sqlalchemy import update, select
    from app.models.models import Booking, BookingStatus
    booking = await db.execute(select(Booking).where(Booking.id == booking_id))
    booking = booking.scalar_one_or_none()
    if not booking:
        raise HTTPException(404, "订单不存在")
    if booking.status not in (BookingStatus.CONFIRMED, BookingStatus.PENDING):
        raise HTTPException(400, "当前订单状态不可标记为未到")
    await db.execute(update(Booking).where(Booking.id == booking_id).values(
        status=BookingStatus.NO_SHOW
    ))
    await db.commit()
    return APIResponse(message="已标记为未到，房间保持已预订状态")
