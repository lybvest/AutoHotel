"""种子数据：初始化房型、房间、管理员账号"""
import asyncio
from app.core.database import init_db, async_session
from app.models.models import RoomType, Room, RoomStatus, SystemConfig, Staff
from app.core.security import hash_password

async def seed():
    await init_db()
    async with async_session() as db:
        from sqlalchemy import select

        # ── 管理员账号 ──
        existing = await db.execute(select(Staff).where(Staff.username == "admin"))
        if not existing.scalar_one_or_none():
            db.add(Staff(
                username="admin", password_hash=hash_password("admin123"),
                display_name="系统管理员", role="admin"
            ))
            print("管理员账号: admin / admin123")

        # ── 房型 ──
        types = [
            {"name": "标准大床房", "code": "STD_KING", "base_price": 198, "capacity": 2,
             "amenities": '["WiFi","空调","电视","独立卫浴"]'},
            {"name": "豪华大床房", "code": "DLX_KING", "base_price": 288, "capacity": 2,
             "amenities": '["WiFi","空调","电视","独立卫浴","阳台"]'},
            {"name": "标准双床房", "code": "STD_TWIN", "base_price": 218, "capacity": 2,
             "amenities": '["WiFi","空调","电视","独立卫浴"]'},
            {"name": "家庭套房", "code": "FAM_SUITE", "base_price": 388, "capacity": 4,
             "amenities": '["WiFi","空调","电视","独立卫浴","客厅","阳台"]'},
        ]
        for t in types:
            existing = await db.execute(select(RoomType).where(RoomType.code == t["code"]))
            if not existing.scalar_one_or_none():
                db.add(RoomType(**t))
        await db.commit()

        result = await db.execute(select(RoomType))
        type_map = {rt.code: rt.id for rt in result.scalars()}

        # ── 房间: 3/4/5 楼, 每层 10 间 ──
        rooms_added = 0
        for floor in [3, 4, 5]:
            for i in range(1, 11):
                room_num = f"{floor}{i:02d}"
                existing = await db.execute(select(Room).where(Room.room_number == room_num))
                if existing.scalar_one_or_none():
                    continue
                if i <= 4: type_id = type_map["STD_KING"]
                elif i <= 8: type_id = type_map["STD_TWIN"]
                elif i == 9: type_id = type_map["DLX_KING"]
                else: type_id = type_map["FAM_SUITE"]
                db.add(Room(room_number=room_num, floor=floor, room_type_id=type_id,
                            lock_device_id=f"LOCK-{room_num}", status=RoomStatus.AVAILABLE))
                rooms_added += 1
        await db.commit()

        # ── 系统配置 ──
        configs = [
            {"key": "hotel_name", "value": "我的酒店", "description": "酒店名称"},
            {"key": "curfew_enabled", "value": "true", "description": "宵禁是否启用"},
            {"key": "curfew_start", "value": "00:00", "description": "宵禁开始时间"},
            {"key": "curfew_end", "value": "06:00", "description": "宵禁结束时间"},
        ]
        for c in configs:
            existing = await db.execute(select(SystemConfig).where(SystemConfig.key == c["key"]))
            if not existing.scalar_one_or_none():
                db.add(SystemConfig(**c))
        await db.commit()

        print(f"种子数据: {len(types)} 房型, {rooms_added} 间客房(新增)")

if __name__ == "__main__":
    asyncio.run(seed())
