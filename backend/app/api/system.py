"""系统配置 API"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from app.core.database import get_db
from app.models.models import SystemConfig
from app.api.auth import require_auth
from app.models.models import Staff

router = APIRouter(prefix="/api/system", tags=["系统配置"])

class ConfigUpdate(BaseModel):
    value: str

@router.get("/configs")
async def get_configs(db: AsyncSession = Depends(get_db), _: Staff = Depends(require_auth)):
    result = await db.execute(select(SystemConfig))
    configs = result.scalars().all()
    return [{"key": c.key, "value": c.value, "description": c.description} for c in configs]

@router.put("/configs/{key}")
async def update_config(key: str, data: ConfigUpdate, db: AsyncSession = Depends(get_db), _: Staff = Depends(require_auth)):
    result = await db.execute(select(SystemConfig).where(SystemConfig.key == key))
    config = result.scalar_one_or_none()
    if config:
        config.value = data.value
    else:
        config = SystemConfig(key=key, value=data.value)
        db.add(config)
    await db.commit()
    return {"message": "配置已更新"}
