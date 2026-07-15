"""访客管理 API"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from datetime import datetime, timezone, timedelta
from app.core.database import get_db
from app.models.models import Visitor
from app.schemas.schemas import VisitorCreate, VisitorOut, APIResponse

router = APIRouter(prefix="/api/visitors", tags=["访客管理"])

@router.get("", response_model=list[VisitorOut])
async def list_visitors(inside_only: bool = Query(False), db: AsyncSession = Depends(get_db)):
    q = select(Visitor)
    if inside_only:
        q = q.where(Visitor.is_inside == True)
    q = q.order_by(Visitor.check_in_time.desc()).limit(50)
    result = await db.execute(q)
    return result.scalars().all()

@router.post("", response_model=VisitorOut)
async def create_visitor(data: VisitorCreate, db: AsyncSession = Depends(get_db)):
    visitor = Visitor(**data.model_dump())
    db.add(visitor)
    await db.commit()
    await db.refresh(visitor)
    return visitor

@router.post("/{visitor_id}/check-out")
async def visitor_check_out(visitor_id: str, db: AsyncSession = Depends(get_db)):
    await db.execute(update(Visitor).where(Visitor.id == visitor_id).values(
        check_out_time=datetime.now(timezone(timedelta(hours=8))), is_inside=False
    ))
    await db.commit()
    return APIResponse(message="访客已离开")
