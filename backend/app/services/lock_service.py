"""门锁服务 —— 抽象层，支持 WiFi 智能锁和制卡机两种模式"""
from datetime import datetime, timedelta
import random
import string
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import update
from app.models.models import Room

# ── 抽象接口 ──

class LockAdapter:
    """门锁适配器基类"""

    async def generate_password(self, room: Room, valid_from: datetime, valid_until: datetime) -> str:
        raise NotImplementedError

    async def revoke_password(self, room: Room):
        raise NotImplementedError

    async def get_status(self, room: Room) -> dict:
        """返回 {online, battery, last_access}"""
        raise NotImplementedError

# ── WiFi 智能锁实现 ──

class SmartLockAdapter(LockAdapter):
    """WiFi 智能锁（涂鸦/通通锁生态）"""

    def __init__(self, mqtt_broker: str = "localhost", mqtt_port: int = 1883):
        self.mqtt_broker = mqtt_broker
        self.mqtt_port = mqtt_port
        # TODO: 连接 MQTT Broker，订阅设备状态

    async def generate_password(self, room: Room, valid_from: datetime, valid_until: datetime) -> str:
        # 生成 6 位随机密码
        password = ''.join(random.choices(string.digits, k=6))
        # TODO: 通过 MQTT 下发密码到门锁设备
        # topic = f"lock/{room.lock_device_id}/password"
        # payload = {"password": password, "valid_from": ..., "valid_until": ...}
        return password

    async def revoke_password(self, room: Room):
        # TODO: 通过 MQTT 清除密码
        pass

    async def get_status(self, room: Room) -> dict:
        # TODO: 查询设备在线状态和电量
        return {"online": True, "battery": 85, "last_access": None}

# ── 制卡机实现 ──

class CardLockAdapter(LockAdapter):
    """传统 RFID 制卡机"""

    def __init__(self, serial_port: str = "COM3"):
        self.serial_port = serial_port
        # TODO: 连接串口制卡机

    async def generate_password(self, room: Room, valid_from: datetime, valid_until: datetime) -> str:
        # 制卡机不需要密码，而是写卡
        # TODO: 通过串口指令写卡
        return "CARD"

    async def revoke_password(self, room: Room):
        # TODO: 退卡逻辑（物理回收卡片）
        pass

    async def get_status(self, room: Room) -> dict:
        return {"online": True, "battery": 100, "last_access": None}

# ── 统一服务 ──

def get_lock_adapter() -> LockAdapter:
    from app.core.config import settings
    if settings.LOCK_TYPE == "smart":
        return SmartLockAdapter(settings.LOCK_MQTT_BROKER, settings.LOCK_MQTT_PORT)
    return CardLockAdapter()

async def assign_room_password(db: AsyncSession, room_id: str,
                                valid_from: datetime, valid_until: datetime) -> str:
    """为房间生成并下发密码"""
    from app.services.room_service import get_room
    room = await get_room(db, room_id)
    if not room:
        raise ValueError("房间不存在")
    adapter = get_lock_adapter()
    password = await adapter.generate_password(room, valid_from, valid_until)
    await db.execute(update(Room).where(Room.id == room_id).values(
        lock_password=password, lock_password_expire=valid_until
    ))
    await db.commit()
    return password

async def revoke_room_password(db: AsyncSession, room_id: str):
    """撤销房间密码"""
    from app.services.room_service import get_room
    room = await get_room(db, room_id)
    if not room:
        raise ValueError("房间不存在")
    adapter = get_lock_adapter()
    await adapter.revoke_password(room)
    await db.execute(update(Room).where(Room.id == room_id).values(
        lock_password="", lock_password_expire=None
    ))
    await db.commit()
