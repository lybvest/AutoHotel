"""Pydantic 请求/响应 Schema"""
from datetime import datetime
from pydantic import BaseModel, Field
from typing import Optional
from app.models.models import (
    RoomStatus, BookingSource, BookingStatus, Gender,
    AlertSeverity, AlertType, CleaningTaskStatus
)

# ── 房间 ──

class RoomTypeCreate(BaseModel):
    name: str; code: str; base_price: float; capacity: int = 2
    description: str = ""; amenities: str = ""

class RoomTypeOut(BaseModel):
    id: str; name: str; code: str; base_price: float; capacity: int
    description: str; amenities: str; is_active: bool
    model_config = {"from_attributes": True}

class RoomCreate(BaseModel):
    room_number: str; floor: int; room_type_id: str
    features: str = ""; lock_device_id: str = ""

class RoomUpdate(BaseModel):
    room_type_id: Optional[str] = None
    status: Optional[RoomStatus] = None
    features: Optional[str] = None
    lock_device_id: Optional[str] = None
    status_since: Optional[datetime] = None
    status_until: Optional[datetime] = None
    status_change_reason: Optional[str] = None

class RoomBrief(BaseModel):
    """简版房间信息，用于嵌套显示"""
    id: str; room_number: str; floor: int
    model_config = {"from_attributes": True}

class RoomOut(BaseModel):
    id: str; room_number: str; floor: int; room_type_id: str
    status: RoomStatus; features: str; lock_device_id: str
    lock_password: str; lock_password_expire: Optional[datetime]
    last_cleaned_at: Optional[datetime]
    status_since: Optional[datetime] = None
    status_until: Optional[datetime] = None
    room_type: Optional[RoomTypeOut] = None
    model_config = {"from_attributes": True}

# ── 客人 ──

class GuestCreate(BaseModel):
    name: str; id_card_number: str; gender: Gender = Gender.UNKNOWN
    phone: str = ""; face_encoding: str = ""; face_image_path: str = ""

class GuestOut(BaseModel):
    id: str; name: str; id_card_number: str; gender: Gender
    phone: str; is_blacklisted: bool; created_at: datetime
    model_config = {"from_attributes": True}

# ── 订单 ──

class BookingCreate(BaseModel):
    guest_name: str; guest_id_card: str; guest_phone: str = ""
    guest_gender: Gender = Gender.UNKNOWN
    room_id: str; source: BookingSource = BookingSource.WALK_IN
    expected_check_in: datetime; expected_check_out: datetime
    deposit: float = 0.0; room_price: float = 0.0
    platform_order_id: str = ""; remark: str = ""
    face_encoding: Optional[str] = None
    face_image_base64: Optional[str] = None

class BookingOut(BaseModel):
    id: str; booking_no: str; guest_id: str; room_id: str
    source: BookingSource; platform_order_id: str
    status: BookingStatus
    check_in_time: Optional[datetime]; check_out_time: Optional[datetime]
    expected_check_in: datetime; expected_check_out: datetime
    deposit: float; room_price: float; total_price: float
    is_paid: bool; payment_method: str; remark: str
    guest: Optional[GuestOut] = None; room: Optional[RoomOut] = None
    model_config = {"from_attributes": True}

class CheckInRequest(BaseModel):
    payment_method: str = "cash"

class CheckOutRequest(BaseModel):
    refund_deposit: float = 0.0

# ── 清洁任务 ──

class CleaningTaskOut(BaseModel):
    id: str; room_id: str; booking_id: Optional[str]
    status: CleaningTaskStatus; assigned_to: str
    created_at: datetime; completed_at: Optional[datetime]
    photo_path: str; remark: str
    room: Optional[RoomBrief] = None
    model_config = {"from_attributes": True}

class CleaningCompleteRequest(BaseModel):
    cleaner_name: str = ""; photo_path: str = ""; remark: str = ""

# ── 预警 ──

class AlertOut(BaseModel):
    id: str; alert_type: AlertType; severity: AlertSeverity
    title: str; message: str; is_resolved: bool
    created_at: datetime
    model_config = {"from_attributes": True}

# ── 访客 ──

class VisitorCreate(BaseModel):
    name: str; id_card_number: str = ""; phone: str = ""
    guest_id: Optional[str] = None; room_id: Optional[str] = None
    visit_reason: str = ""

class VisitorOut(BaseModel):
    id: str; name: str; id_card_number: str; phone: str
    guest_id: Optional[str]; room_id: Optional[str]
    visit_reason: str; check_in_time: datetime
    check_out_time: Optional[datetime]; is_inside: bool
    model_config = {"from_attributes": True}

# ── 操作日志 ──

class AuditLogOut(BaseModel):
    id: str; operator: str; action: str; entity_type: str
    entity_id: str; detail: str; created_at: datetime
    model_config = {"from_attributes": True}

# ── 通用 ──

class APIResponse(BaseModel):
    success: bool = True; message: str = "ok"; data: Optional[dict] = None

class DashboardStats(BaseModel):
    total_rooms: int; occupied_rooms: int; available_rooms: int
    dirty_rooms: int; maintenance_rooms: int
    today_check_ins: int; today_check_outs: int
    today_revenue: float; pending_alerts: int
