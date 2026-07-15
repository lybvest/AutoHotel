"""清洁任务 API"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.schemas.schemas import CleaningTaskOut, CleaningCompleteRequest, APIResponse
from app.services import cleaning_service
from app.services.notification_service import notify_cleaning_complete

router = APIRouter(prefix="/api/cleaning", tags=["清洁管理"])

@router.get("/tasks", response_model=list[CleaningTaskOut])
async def list_tasks(pending_only: bool = Query(True), db: AsyncSession = Depends(get_db)):
    if pending_only:
        return await cleaning_service.get_pending_tasks(db)
    return await cleaning_service.get_all_tasks(db)

@router.post("/tasks/{task_id}/start")
async def start_task(task_id: str, cleaner: str = Query(""), db: AsyncSession = Depends(get_db)):
    try:
        await cleaning_service.start_cleaning(db, task_id, cleaner)
        return APIResponse(message="已开始清洁")
    except ValueError as e:
        raise HTTPException(400, str(e))

@router.post("/tasks/{task_id}/complete")
async def complete_task(task_id: str, data: CleaningCompleteRequest, db: AsyncSession = Depends(get_db)):
    try:
        task = await cleaning_service.complete_cleaning(
            db, task_id, data.photo_path, data.remark
        )
        from app.services.room_service import get_room
        room = await get_room(db, task.room_id)
        cleaner = data.cleaner_name or task.assigned_to or "清洁员"
        if room:
            await notify_cleaning_complete(room.room_number, cleaner)
        return APIResponse(message=f"房间 {room.room_number if room else ''} 清洁完成，已归位上架")
    except ValueError as e:
        raise HTTPException(400, str(e))
