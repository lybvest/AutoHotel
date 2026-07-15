"""定时报表 API"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.services.report_service import generate_daily_report, push_daily_report

router = APIRouter(prefix="/api/reports", tags=["定时报表"])

@router.get("/daily")
async def get_daily_report(db: AsyncSession = Depends(get_db)):
    return {"report": await generate_daily_report(db)}

@router.post("/push")
async def push_report(db: AsyncSession = Depends(get_db)):
    report = await push_daily_report(db)
    return {"message": "报表已推送", "report": report}
