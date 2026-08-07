"""SQLAlchemy 数据模型 —— 全部表定义"""
import uuid
from datetime import datetime, timezone, timedelta

def now_china():
    return datetime.now(timezone(timedelta(hours=8)))

from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, ForeignKey, Text, Enum as SAEnum
from app.core.config import settings

# pgvector support
try:
    from pgvector.sqlalchemy import Vector
    HAS_PGVECTOR = True
except ImportError:
    Vector = None
    HAS_PGVECTOR = False
from sqlalchemy.orm import relationship
from app.core.database import Base
import enum

def gen_uuid():
    return str(uuid.uuid4())

# ── 枚举 ──────────────────────────────────────────────

class RoomStatus(str, enum.Enum):
    AVAILABLE = "available"       # 空闲
    OCCUPIED = "occupied"         # 已入住
    DIRTY = "dirty"               # 脏房(待打扫)
    MAINTENANCE = "maintenance"   # 维修中
    RESERVED = "reserved"         # 已预订

class BookingSource(str, enum.Enum):
    WALK_IN = "walk_in"           # 散客
    MEITUAN = "meituan"           # 美团
    FLIGGY = "fliggy"             # 飞猪
    CTRIP = "ctrip"               # 携程
    PHONE = "phone"               # 电话预订
    OTHER = "other"

class BookingStatus(str, enum.Enum):
    PENDING = "pending"           # 待确认
    CONFIRMED = "confirmed"       # 已确认
    CHECKED_IN = "checked_in"     # 已入住
    CHECKED_OUT = "checked_out"   # 已退房
    CANCELLED = "cancelled"       # 已取消
    NO_SHOW = "no_show"           # 未到

class Gender(str, enum.Enum):
    MALE = "male"
    FEMALE = "female"
    UNKNOWN = "unknown"

class AlertSeverity(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"

class AlertType(str, enum.Enum):
    STRANGER_DETECTED = "stranger_detected"
    TAILGATING = "tailgating"
    CURFEW_VIOLATION = "curfew_violation"
    LONG_STAY_NO_ACTIVITY = "long_stay_no_activity"
    DOOR_LOCK_LOW_BATTERY = "door_lock_low_battery"
    CAMERA_OFFLINE = "camera_offline"
    ROOM_NOT_CLEANED = "room_not_cleaned"
    BLACKLIST_MATCH = "blacklist_match"
    MINOR_ALONE = "minor_alone"
    SYSTEM_ERROR = "system_error"

class CleaningTaskStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    VERIFIED = "verified"

# ── 模型 ──────────────────────────────────────────────

class RoomType(Base):
    __tablename__ = "room_types"
    id = Column(String, primary_key=True, default=gen_uuid)
    name = Column(String(50), nullable=False, comment="房型名称 如: 标准大床房")
    code = Column(String(20), unique=True, nullable=False, comment="房型编码")
    base_price = Column(Float, nullable=False, comment="基础房价")
    capacity = Column(Integer, default=2, comment="可住人数")
    description = Column(Text, default="")
    amenities = Column(Text, default="", comment="设施 JSON 数组")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=now_china)
    rooms = relationship("Room", back_populates="room_type")


class Room(Base):
    __tablename__ = "rooms"
    id = Column(String, primary_key=True, default=gen_uuid)
    room_number = Column(String(10), unique=True, nullable=False, index=True, comment="房间号 如 305")
    floor = Column(Integer, nullable=False, comment="楼层")
    room_type_id = Column(String, ForeignKey("room_types.id"), nullable=False)
    status = Column(SAEnum(RoomStatus), default=RoomStatus.AVAILABLE, comment="房间状态")
    features = Column(Text, default="", comment="特征 JSON: 朝向/窗户/阳台等")
    lock_device_id = Column(String(100), default="", comment="门锁设备ID")
    lock_password = Column(String(20), default="", comment="当前有效密码")
    lock_password_expire = Column(DateTime, nullable=True, comment="密码过期时间")
    last_cleaned_at = Column(DateTime, nullable=True)
    status_since = Column(DateTime, nullable=True, comment="状态开始时间")
    status_until = Column(DateTime, nullable=True, comment="状态结束时间")
    created_at = Column(DateTime, default=now_china)
    room_type = relationship("RoomType", back_populates="rooms")


class Guest(Base):
    __tablename__ = "guests"
    id = Column(String, primary_key=True, default=gen_uuid)
    name = Column(String(50), nullable=False, comment="姓名")
    id_card_number = Column(String(18), unique=True, nullable=False, index=True, comment="身份证号")
    gender = Column(SAEnum(Gender), default=Gender.UNKNOWN)
    phone = Column(String(20), default="")
    face_encoding = Column(Text, default="", comment="人脸特征向量 JSON")
    face_image_path = Column(String(500), default="")
    is_blacklisted = Column(Boolean, default=False)
    blacklist_reason = Column(Text, default="")
    car_plate = Column(String(20), default="", comment="车牌号")
    preferences = Column(Text, default="", comment="客人偏好/备注")
    created_at = Column(DateTime, default=now_china)
    updated_at = Column(DateTime, default=now_china, onupdate=now_china)


class Booking(Base):
    __tablename__ = "bookings"
    id = Column(String, primary_key=True, default=gen_uuid)
    booking_no = Column(String(30), unique=True, nullable=False, index=True, comment="订单号")
    guest_id = Column(String, ForeignKey("guests.id"), nullable=False)
    room_id = Column(String, ForeignKey("rooms.id"), nullable=False)
    source = Column(SAEnum(BookingSource), default=BookingSource.WALK_IN)
    platform_order_id = Column(String(100), default="", comment="OTA 平台订单号")
    platform_name = Column(String(50), default="", comment="来源平台名称")
    status = Column(SAEnum(BookingStatus), default=BookingStatus.PENDING)
    check_in_time = Column(DateTime, nullable=True, comment="实际入住时间")
    check_out_time = Column(DateTime, nullable=True, comment="实际退房时间")
    expected_check_in = Column(DateTime, nullable=False, comment="预计入住")
    expected_check_out = Column(DateTime, nullable=False, comment="预计退房")
    deposit = Column(Float, default=0.0, comment="押金")
    room_price = Column(Float, default=0.0, comment="房费/晚")
    total_price = Column(Float, default=0.0, comment="总价")
    is_paid = Column(Boolean, default=False)
    payment_method = Column(String(30), default="")
    remark = Column(Text, default="")
    created_at = Column(DateTime, default=now_china)
    guest = relationship("Guest")
    room = relationship("Room")


class AccessLog(Base):
    """客人与监控的出入记录"""
    __tablename__ = "access_logs"
    id = Column(String, primary_key=True, default=gen_uuid)
    guest_id = Column(String, ForeignKey("guests.id"), nullable=True)
    booking_id = Column(String, ForeignKey("bookings.id"), nullable=True)
    camera_id = Column(String(20), nullable=False, comment="摄像头编号")
    camera_location = Column(String(100), default="", comment="摄像头位置描述")
    event_type = Column(String(30), nullable=False, comment="enter/exit/pass")
    direction = Column(String(10), default="", comment="in/out")
    confidence = Column(Float, default=0.0, comment="识别置信度")
    snapshot_path = Column(String(500), default="")
    timestamp = Column(DateTime, default=now_china, index=True)


class StrangerLog(Base):
    """未登记人员检测记录"""
    __tablename__ = "stranger_logs"
    id = Column(String, primary_key=True, default=gen_uuid)
    stranger_label = Column(String(20), nullable=False, comment="临时编号 如 STR-001")
    camera_id = Column(String(20), nullable=False)
    camera_location = Column(String(100), default="")
    first_seen = Column(DateTime, default=now_china)
    last_seen = Column(DateTime, default=now_china)
    snapshot_path = Column(String(500), default="")
    is_handled = Column(Boolean, default=False, comment="是否已处理")
    handled_by = Column(String(50), default="")
    handled_at = Column(DateTime, nullable=True)


class Alert(Base):
    """预警记录"""
    __tablename__ = "alerts"
    id = Column(String, primary_key=True, default=gen_uuid)
    alert_type = Column(SAEnum(AlertType), nullable=False)
    severity = Column(SAEnum(AlertSeverity), default=AlertSeverity.WARNING)
    title = Column(String(200), nullable=False)
    message = Column(Text, default="")
    related_entity_type = Column(String(50), default="", comment="关联实体类型 room/guest/booking")
    related_entity_id = Column(String(100), default="")
    is_resolved = Column(Boolean, default=False)
    resolved_by = Column(String(50), default="")
    resolved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=now_china, index=True)


class CleaningTask(Base):
    """清洁任务"""
    __tablename__ = "cleaning_tasks"
    id = Column(String, primary_key=True, default=gen_uuid)
    room_id = Column(String, ForeignKey("rooms.id"), nullable=False)
    booking_id = Column(String, ForeignKey("bookings.id"), nullable=True, comment="关联退房订单")
    status = Column(SAEnum(CleaningTaskStatus), default=CleaningTaskStatus.PENDING)
    assigned_to = Column(String(50), default="")
    created_at = Column(DateTime, default=now_china)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    verified_at = Column(DateTime, nullable=True)
    photo_path = Column(String(500), default="", comment="清洁完成后照片")
    remark = Column(Text, default="")
    room = relationship("Room")


class OTAPlatform(Base):
    """OTA 平台配置"""
    __tablename__ = "ota_platforms"
    id = Column(String, primary_key=True, default=gen_uuid)
    name = Column(String(50), unique=True, nullable=False)
    api_url = Column(String(500), default="")
    api_key = Column(String(500), default="")
    api_secret = Column(String(500), default="")
    hotel_id = Column(String(100), default="", comment="酒店在平台的 ID")
    is_enabled = Column(Boolean, default=False)
    sync_interval = Column(Integer, default=300, comment="同步间隔(秒)")
    last_sync_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=now_china)


class OTASyncLog(Base):
    """OTA 同步日志"""
    __tablename__ = "ota_sync_logs"
    id = Column(String, primary_key=True, default=gen_uuid)
    platform_name = Column(String(50), nullable=False)
    action = Column(String(50), nullable=False, comment="pull_orders/push_rooms/sync_price")
    status = Column(String(20), default="success", comment="success/failed")
    detail = Column(Text, default="")
    created_at = Column(DateTime, default=now_china)


class Visitor(Base):
    """访客登记"""
    __tablename__ = "visitors"
    id = Column(String, primary_key=True, default=gen_uuid)
    name = Column(String(50), nullable=False)
    id_card_number = Column(String(18), default="")
    phone = Column(String(20), default="")
    guest_id = Column(String, ForeignKey("guests.id"), nullable=True, comment="关联住客")
    room_id = Column(String, ForeignKey("rooms.id"), nullable=True)
    visit_reason = Column(String(200), default="")
    check_in_time = Column(DateTime, default=now_china)
    check_out_time = Column(DateTime, nullable=True)
    is_inside = Column(Boolean, default=True)
    created_at = Column(DateTime, default=now_china)


class SystemConfig(Base):
    """系统配置键值表"""
    __tablename__ = "system_configs"
    id = Column(String, primary_key=True, default=gen_uuid)
    key = Column(String(100), unique=True, nullable=False)
    value = Column(Text, default="")
    description = Column(String(200), default="")
    updated_at = Column(DateTime, default=now_china, onupdate=now_china)

class Staff(Base):
    """酒店员工/系统用户"""
    __tablename__ = "staff"
    id = Column(String, primary_key=True, default=gen_uuid)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password_hash = Column(String(200), nullable=False)
    display_name = Column(String(50), nullable=False, comment="显示名称")
    role = Column(String(20), default="staff", comment="admin/manager/staff")
    phone = Column(String(20), default="")
    is_active = Column(Boolean, default=True)
    last_login = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=now_china)

class AuditLog(Base):
    """操作审计日志"""
    __tablename__ = "audit_logs"
    id = Column(String, primary_key=True, default=gen_uuid)
    operator = Column(String(50), default="system", comment="操作人")
    action = Column(String(50), nullable=False, comment="操作类型: check_in/check_out/create_booking/clean_complete 等")
    entity_type = Column(String(50), default="", comment="实体类型: booking/room/guest")
    entity_id = Column(String(100), default="")
    detail = Column(Text, default="", comment="操作详情 JSON")
    created_at = Column(DateTime, default=now_china, index=True)

class PriceRule(Base):
    """价格策略：平日/周末/节假日/连住折扣"""
    __tablename__ = "price_rules"
    id = Column(String, primary_key=True, default=gen_uuid)
    room_type_id = Column(String, ForeignKey("room_types.id"), nullable=True, comment="适用房型，空=全部")
    name = Column(String(100), nullable=False, comment="策略名称")
    rule_type = Column(String(30), nullable=False, comment="weekday/weekend/holiday/long_stay/early_bird")
    adjustment = Column(Float, default=0.0, comment="调整值: 正数加价, 负数折扣, 0=原价")
    adjustment_type = Column(String(10), default="percent", comment="percent/fixed")
    min_stay_nights = Column(Integer, default=0, comment="连住最少天数(long_stay时使用)")
    advance_days = Column(Integer, default=0, comment="提前预订天数(early_bird时使用)")
    priority = Column(Integer, default=0, comment="优先级，数字越大越优先")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=now_china)


class DepositRecord(Base):
    """押金流水"""
    __tablename__ = "deposit_records"
    id = Column(String, primary_key=True, default=gen_uuid)
    booking_id = Column(String, ForeignKey("bookings.id"), nullable=False)
    amount = Column(Float, default=0.0, comment="金额，正数=收取，负数=退还/扣款")
    record_type = Column(String(20), nullable=False, comment="charge/refund/deduct")
    reason = Column(String(200), default="", comment="原因")
    operator = Column(String(50), default="system")
    created_at = Column(DateTime, default=now_china)




class TrajectorySession(Base):
    """?????????????"""
    __tablename__ = "trajectory_sessions"
    id = Column(String, primary_key=True, default=gen_uuid)
    person_id = Column(String(50), nullable=False, index=True, comment="??ID (PID-xxxx)")
    guest_id = Column(String, ForeignKey("guests.id"), nullable=True, comment="????ID")
    guest_name = Column(String(50), default="")
    stranger_label = Column(String(20), default="")
    camera_id = Column(String(20), nullable=False)
    camera_location = Column(String(100), default="")
    event_type = Column(String(30), default="pass", comment="enter/exit/pass/first_seen")
    direction = Column(String(20), default="")
    snapshot_path = Column(String(500), default="")
    session_start = Column(DateTime, default=now_china, comment="??????????")
    session_end = Column(DateTime, nullable=True, comment="??????????")
    appearance_count = Column(Integer, default=1, comment="????")
    created_at = Column(DateTime, default=now_china, index=True)


class MaintenanceOrder(Base):
    """维修工单"""
    __tablename__ = "maintenance_orders"
    id = Column(String, primary_key=True, default=gen_uuid)
    room_id = Column(String, ForeignKey("rooms.id"), nullable=False)
    issue = Column(Text, nullable=False, comment="故障描述")
    reporter = Column(String(50), default="", comment="报修人")
    status = Column(String(20), default="pending", comment="pending/in_progress/completed/verified")
    assigned_to = Column(String(50), default="", comment="维修人员")
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    verified_at = Column(DateTime, nullable=True)
    cost = Column(Float, default=0.0, comment="维修费用")
    remark = Column(Text, default="")
    created_at = Column(DateTime, default=now_china)
    room = relationship("Room")
