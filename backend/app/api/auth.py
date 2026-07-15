"""认证 API"""
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from app.core.database import get_db
from app.core.security import hash_password, verify_password, create_access_token, decode_access_token
from app.models.models import Staff

router = APIRouter(prefix="/api/auth", tags=["认证"])
security = HTTPBearer(auto_error=False)

class LoginRequest(BaseModel):
    username: str
    password: str
    remember_me: bool = False

class LoginResponse(BaseModel):
    token: str
    username: str
    display_name: str
    role: str

class StaffCreate(BaseModel):
    username: str
    password: str
    display_name: str
    role: str = "staff"
    phone: str = ""

# ── 当前用户依赖 ──

async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> Staff | None:
    """从 JWT 解析当前用户，可选认证（不强制）"""
    if credentials is None:
        return None
    payload = decode_access_token(credentials.credentials)
    if payload is None:
        return None
    user_id = payload.get("sub")
    if not user_id:
        return None
    result = await db.execute(select(Staff).where(Staff.id == user_id, Staff.is_active == True))
    return result.scalar_one_or_none()

async def require_auth(user: Staff | None = Depends(get_current_user)) -> Staff:
    """强制认证"""
    if user is None:
        raise HTTPException(401, "请先登录")
    return user

# ── 路由 ──

@router.post("/login", response_model=LoginResponse,
             summary="????",
             description="????????? remember_me ????30??????? JWT token?")
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Staff).where(Staff.username == data.username))
    staff = result.scalar_one_or_none()
    if not staff or not verify_password(data.password, staff.password_hash):
        raise HTTPException(401, "用户名或密码错误")
    if not staff.is_active:
        raise HTTPException(403, "账号已被禁用")

    await db.execute(update(Staff).where(Staff.id == staff.id).values(last_login=datetime.now(timezone(timedelta(hours=8)))))
    await db.commit()

    token = create_access_token({"sub": staff.id, "role": staff.role})
    return LoginResponse(token=token, username=staff.username,
                         display_name=staff.display_name, role=staff.role)

@router.post("/register",
             summary="????",
             description="????????????????????????????????")
async def register(data: StaffCreate, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(Staff).where(Staff.username == data.username))
    if existing.scalar_one_or_none():
        raise HTTPException(400, "用户名已存在")
    staff = Staff(
        username=data.username, password_hash=hash_password(data.password),
        display_name=data.display_name, role=data.role, phone=data.phone
    )
    db.add(staff)
    await db.commit()
    return {"message": "注册成功"}

@router.get("/me",
            summary="??????",
            description="????????????????? JWT token??")
async def me(user: Staff = Depends(require_auth)):
    return {"username": user.username, "display_name": user.display_name, "role": user.role}

@router.get("/staff")
async def list_staff(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Staff).where(Staff.is_active == True))
    return result.scalars().all()
