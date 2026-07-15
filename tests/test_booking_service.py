"""????????"""
import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import booking_service
from app.models.models import BookingStatus, RoomStatus, BookingSource


def now_plus(hours: int = 0, days: int = 0) -> datetime:
    return datetime.now(timezone(timedelta(hours=8))) + timedelta(hours=hours, days=days)


class TestCreateBooking:
    async def test_create_walk_in_booking(self, db_with_guest: AsyncSession):
        """??????"""
        rooms = await db_with_guest.execute(
            __import__("sqlalchemy").select(
                __import__("app.models.models", fromlist=["Room"]).Room
            ).where(
                __import__("app.models.models", fromlist=["RoomStatus"]).RoomStatus.AVAILABLE
                == RoomStatus.AVAILABLE
            ).limit(1)
        )
        room = rooms.scalars().first()
        assert room is not None

        booking = await booking_service.create_booking(
            db_with_guest,
            {
                "guest_name": "???",
                "guest_id_card": "110101199001015678",
                "guest_phone": "13800000002",
                "room_id": room.id,
                "source": BookingSource.WALK_IN,
                "expected_check_in": now_plus(hours=1),
                "expected_check_out": now_plus(days=2),
                "room_price": 198,
                "deposit": 200,
            },
            operator="test",
        )
        assert booking is not None
        assert booking.booking_no.startswith("BK")
        assert booking.status == BookingStatus.CONFIRMED
        assert booking.guest.name == "???"

    async def test_blacklisted_guest_rejected(self, db_with_guest: AsyncSession):
        """????????"""
        from app.models.models import Guest
        guests = await db_with_guest.execute(
            __import__("sqlalchemy").select(Guest).limit(1)
        )
        guest = guests.scalars().first()
        guest.is_blacklisted = True
        guest.blacklist_reason = "????"
        await db_with_guest.commit()

        rooms = await db_with_guest.execute(
            __import__("sqlalchemy").select(
                __import__("app.models.models", fromlist=["Room"]).Room
            ).limit(1)
        )
        room = rooms.scalars().first()

        from app.models.models import BookingSource
        with pytest.raises(ValueError, match="???"):
            await booking_service.create_booking(
                db_with_guest,
                {
                    "guest_name": guest.name,
                    "guest_id_card": guest.id_card_number,
                    "room_id": room.id,
                    "source": BookingSource.WALK_IN,
                    "expected_check_in": now_plus(hours=1),
                    "expected_check_out": now_plus(days=2),
                    "room_price": 0,
                },
            )

    async def test_room_not_available(self, db_with_guest: AsyncSession):
        """????????"""
        from app.models.models import Room, BookingSource
        rooms = await db_with_guest.execute(
            __import__("sqlalchemy").select(Room).where(Room.status == RoomStatus.OCCUPIED)
        )
        room = rooms.scalars().first()
        if room is None:
            # ????
            rooms = await db_with_guest.execute(
                __import__("sqlalchemy").select(Room).where(Room.status == RoomStatus.AVAILABLE).limit(1)
            )
            room = rooms.scalars().first()
            room.status = RoomStatus.OCCUPIED
            await db_with_guest.commit()

        with pytest.raises(ValueError, match="?????"):
            await booking_service.create_booking(
                db_with_guest,
                {
                    "guest_name": "??",
                    "guest_id_card": "110101199001019999",
                    "room_id": room.id,
                    "source": BookingSource.WALK_IN,
                    "expected_check_in": now_plus(hours=1),
                    "expected_check_out": now_plus(days=2),
                    "room_price": 0,
                },
            )


class TestCheckInOut:
    async def test_full_check_in_check_out_cycle(self, db_with_guest: AsyncSession):
        """?????-????"""
        from app.models.models import Room, BookingSource
        rooms = await db_with_guest.execute(
            __import__("sqlalchemy").select(Room).where(Room.status == RoomStatus.AVAILABLE).limit(1)
        )
        room = rooms.scalars().first()

        booking = await booking_service.create_booking(
            db_with_guest,
            {
                "guest_name": "????",
                "guest_id_card": "110101199001017777",
                "room_id": room.id,
                "source": BookingSource.WALK_IN,
                "expected_check_in": now_plus(hours=1),
                "expected_check_out": now_plus(days=1),
                "room_price": 198,
            },
            operator="test",
        )
        assert booking.status == BookingStatus.CONFIRMED

        # ??
        checked_in = await booking_service.check_in(
            db_with_guest, booking.id, payment_method="cash", operator="test"
        )
        assert checked_in.status == BookingStatus.CHECKED_IN
        assert checked_in.check_in_time is not None
        assert checked_in.total_price > 0

        # ??????
        from app.models.models import Room, RoomStatus
        rooms_check = await db_with_guest.execute(
            __import__("sqlalchemy").select(Room).where(Room.id == room.id)
        )
        room_after = rooms_check.scalars().first()
        assert room_after.status == RoomStatus.OCCUPIED

        # ??
        checked_out = await booking_service.check_out(
            db_with_guest, booking.id, operator="test"
        )
        assert checked_out.status == BookingStatus.CHECKED_OUT
        assert checked_out.check_out_time is not None

        # ???????
        rooms_check2 = await db_with_guest.execute(
            __import__("sqlalchemy").select(Room).where(Room.id == room.id)
        )
        room_final = rooms_check2.scalars().first()
        assert room_final.status == RoomStatus.DIRTY

    async def test_cannot_check_out_twice(self, db_with_guest: AsyncSession):
        """??????"""
        from app.models.models import Room, BookingSource
        rooms = await db_with_guest.execute(
            __import__("sqlalchemy").select(Room).where(Room.status == RoomStatus.AVAILABLE).limit(1)
        )
        room = rooms.scalars().first()
        booking = await booking_service.create_booking(
            db_with_guest,
            {
                "guest_name": "????",
                "guest_id_card": "110101199001016666",
                "room_id": room.id,
                "source": BookingSource.WALK_IN,
                "expected_check_in": now_plus(hours=1),
                "expected_check_out": now_plus(days=1),
                "room_price": 198,
            },
        )
        await booking_service.check_in(db_with_guest, booking.id, operator="test")
        await booking_service.check_out(db_with_guest, booking.id, operator="test")

        with pytest.raises(ValueError, match="???????"):
            await booking_service.check_out(db_with_guest, booking.id, operator="test")


class TestGetBookings:
    async def test_list_all_bookings(self, db_with_guest: AsyncSession):
        """??????"""
        bookings = await booking_service.get_bookings(db_with_guest)
        assert isinstance(bookings, list)

    async def test_filter_by_status(self, db_with_guest: AsyncSession):
        """?????"""
        from app.models.models import Room, BookingSource
        rooms = await db_with_guest.execute(
            __import__("sqlalchemy").select(Room).where(Room.status == RoomStatus.AVAILABLE).limit(1)
        )
        room = rooms.scalars().first()
        await booking_service.create_booking(
            db_with_guest,
            {
                "guest_name": "????",
                "guest_id_card": "110101199001015555",
                "room_id": room.id,
                "source": BookingSource.WALK_IN,
                "expected_check_in": now_plus(hours=1),
                "expected_check_out": now_plus(days=1),
                "room_price": 198,
            },
        )
        confirmed = await booking_service.get_bookings(db_with_guest, status="confirmed")
        assert all(b.status == BookingStatus.CONFIRMED for b in confirmed)
