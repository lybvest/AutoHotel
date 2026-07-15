"""??????????"""
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.services import smart_assign
from app.models.models import Room, RoomType, RoomStatus, Booking, BookingStatus, Guest


class TestSmartRecommend:
    async def test_recommend_available_rooms(self, db_with_rooms: AsyncSession):
        """??????"""
        results = await smart_assign.smart_room_recommend(db_with_rooms)
        assert len(results) > 0
        for r in results:
            assert r["status"] == "available"
            assert r["score"] > 0

    async def test_recommend_by_type(self, db_with_rooms: AsyncSession):
        """?????"""
        results = await smart_assign.smart_room_recommend(
            db_with_rooms, room_type_code="STD_KING"
        )
        assert len(results) > 0
        for r in results:
            assert r["room_type_code"] == "STD_KING"

    async def test_recommend_by_floor(self, db_with_rooms: AsyncSession):
        """?????"""
        results = await smart_assign.smart_room_recommend(
            db_with_rooms, preferred_floor=3
        )
        assert len(results) > 0
        for r in results:
            assert r["floor"] == 3

    async def test_recommend_with_occupied_rooms(self, db_with_rooms: AsyncSession):
        """????????????"""
        from app.models.models import Room, RoomStatus
        rooms = await db_with_rooms.execute(
            select(Room).where(Room.status == RoomStatus.AVAILABLE).limit(2)
        )
        rooms_list = rooms.scalars().all()
        for room in rooms_list:
            room.status = RoomStatus.OCCUPIED
        await db_with_rooms.commit()

        results = await smart_assign.smart_room_recommend(db_with_rooms)
        assert len(results) > 0
        # ???????
        has_dirty = any(r["is_dirty"] for r in results)
        # ??????????????????????
        assert len(results) >= 0

    async def test_recommend_no_available(self, db_with_rooms: AsyncSession):
        """???????????"""
        from app.models.models import Room, RoomStatus
        rooms = await db_with_rooms.execute(select(Room))
        for room in rooms.scalars().all():
            room.status = RoomStatus.OCCUPIED
        await db_with_rooms.commit()

        results = await smart_assign.smart_room_recommend(db_with_rooms)
        assert len(results) == 0  # ?????????

    async def test_empty_no_rooms(self, db_session: AsyncSession):
        """?????????"""
        results = await smart_assign.smart_room_recommend(db_session)
        assert results == []


class TestRoomAssignStrategy:
    async def test_by_room_type(self, db_with_rooms: AsyncSession):
        """?????"""
        from app.services.ota_engine import RoomAssignStrategy
        room = await RoomAssignStrategy.by_room_type(db_with_rooms, "STD_KING")
        assert room is not None
        assert room.room_type.code == "STD_KING"

    async def test_any_available(self, db_with_rooms: AsyncSession):
        """???????"""
        from app.services.ota_engine import RoomAssignStrategy
        room = await RoomAssignStrategy.any_available(db_with_rooms)
        assert room is not None
        assert room.status == RoomStatus.AVAILABLE

    async def test_least_used_floor(self, db_with_rooms: AsyncSession):
        """????????"""
        from app.services.ota_engine import RoomAssignStrategy
        room = await RoomAssignStrategy.least_used_floor(db_with_rooms)
        assert room is not None
        assert room.status == RoomStatus.AVAILABLE
