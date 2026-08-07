import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app
from app.models.models import (
    RoomType, Room, RoomStatus, Guest, Gender, Staff,
    Booking, BookingStatus, BookingSource, SystemConfig,
    CleaningTask, CleaningTaskStatus, Alert, AlertType, AlertSeverity,
    Visitor, OTAPlatform, PriceRule, MaintenanceOrder
)

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"

engine = create_async_engine(TEST_DB_URL, echo=False)
TestSession = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def override_get_db():
    async with TestSession() as session:
        try:
            yield session
        finally:
            await session.close()


app.dependency_overrides[get_db] = override_get_db


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def auth_headers(client):
    async with TestSession() as db:
        staff = Staff(
            username="admin", password_hash=hash_password("admin123"),
            display_name="Admin", role="admin"
        )
        db.add(staff)
        await db.commit()

    r = await client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert r.status_code == 200
    token = r.json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def seed_data(auth_headers, client):
    async with TestSession() as db:
        rt = RoomType(id="rt1", name="Standard King", code="STD_KING", base_price=198, capacity=2)
        db.add(rt)
        await db.flush()

        for i in range(1, 6):
            db.add(Room(room_number=f"30{i}", floor=3, room_type_id="rt1",
                        status=RoomStatus.AVAILABLE, lock_device_id=f"LOCK-30{i}"))

        guest = Guest(name="Test Guest", id_card_number="110101199001011234",
                      gender=Gender.MALE, phone="13800000001")
        db.add(guest)
        await db.commit()

    return {"room_type": rt, "guest": guest}


class TestAuthAPI:
    async def test_login_success(self, client, auth_headers):
        assert auth_headers

    async def test_login_fail(self, client):
        r = await client.post("/api/auth/login", json={"username": "bad", "password": "wrong"})
        assert r.status_code == 401

    async def test_register_public(self, client):
        r = await client.post("/api/auth/register", json={
            "username": "newuser", "password": "pass123", "display_name": "New", "role": "staff"
        })
        assert r.status_code == 200

    async def test_register_staff(self, client, auth_headers):
        r = await client.post("/api/auth/register", headers=auth_headers, json={
            "username": "staff1", "password": "pass123", "display_name": "Staff 1", "role": "staff"
        })
        assert r.status_code == 200

    async def test_me(self, client, auth_headers):
        r = await client.get("/api/auth/me", headers=auth_headers)
        assert r.status_code == 200
        data = r.json()
        assert data["username"] == "admin"
        assert data["role"] == "admin"

    async def test_me_unauthorized(self, client):
        r = await client.get("/api/auth/me")
        assert r.status_code == 401

    async def test_list_staff(self, client, auth_headers):
        r = await client.get("/api/auth/staff", headers=auth_headers)
        assert r.status_code == 200
        assert len(r.json()) >= 1


class TestRoomsAPI:
    async def test_list_rooms_empty(self, client, auth_headers):
        r = await client.get("/api/rooms", headers=auth_headers)
        assert r.status_code == 200
        assert r.json() == []

    async def test_list_rooms_with_data(self, client, auth_headers, seed_data):
        r = await client.get("/api/rooms", headers=auth_headers)
        assert r.status_code == 200
        assert len(r.json()) == 5

    async def test_list_rooms_by_floor(self, client, auth_headers, seed_data):
        r = await client.get("/api/rooms?floor=3", headers=auth_headers)
        assert r.status_code == 200
        assert len(r.json()) == 5

    async def test_list_rooms_by_status(self, client, auth_headers, seed_data):
        r = await client.get("/api/rooms?status=available", headers=auth_headers)
        assert r.status_code == 200
        assert all(room["status"] == "available" for room in r.json())

    async def test_get_room_types(self, client, auth_headers, seed_data):
        r = await client.get("/api/rooms/types", headers=auth_headers)
        assert r.status_code == 200
        assert len(r.json()) == 1
        assert r.json()[0]["code"] == "STD_KING"

    async def test_get_room_types_availability(self, client, auth_headers, seed_data):
        r = await client.get("/api/rooms/types/availability", headers=auth_headers)
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 1
        assert data[0]["available_count"] == 5
        assert data[0]["base_price"] == 198

    async def test_create_room(self, client, auth_headers, seed_data):
        r = await client.post("/api/rooms", headers=auth_headers, json={
            "room_number": "601", "floor": 6, "room_type_id": "rt1"
        })
        assert r.status_code == 200
        assert r.json()["room_number"] == "601"

    async def test_create_room_duplicate(self, client, auth_headers, seed_data):
        r = await client.post("/api/rooms", headers=auth_headers, json={
            "room_number": "301", "floor": 3, "room_type_id": "rt1"
        })
        assert r.status_code == 400

    async def test_get_room_detail(self, client, auth_headers, seed_data):
        rooms = (await client.get("/api/rooms", headers=auth_headers)).json()
        room_id = rooms[0]["id"]
        r = await client.get(f"/api/rooms/{room_id}", headers=auth_headers)
        assert r.status_code == 200

    async def test_update_room(self, client, auth_headers, seed_data):
        rooms = (await client.get("/api/rooms", headers=auth_headers)).json()
        room_id = rooms[0]["id"]
        r = await client.put(f"/api/rooms/{room_id}", headers=auth_headers, json={
            "status": "dirty", "status_change_reason": "test"
        })
        assert r.status_code == 200

    async def test_create_room_type(self, client, auth_headers):
        r = await client.post("/api/rooms/types", headers=auth_headers, json={
            "name": "Deluxe Suite", "code": "DLX_SUITE", "base_price": 388, "capacity": 2
        })
        assert r.status_code == 200
        assert r.json()["code"] == "DLX_SUITE"


class TestGuestsAPI:
    async def test_search_guests(self, client, auth_headers, seed_data):
        r = await client.get("/api/guests?keyword=Test", headers=auth_headers)
        assert r.status_code == 200
        assert len(r.json()) >= 1

    async def test_search_guests_empty(self, client, auth_headers):
        r = await client.get("/api/guests", headers=auth_headers)
        assert r.status_code == 200
        assert r.json() == []

    async def test_get_guest_by_id_card(self, client, auth_headers, seed_data):
        r = await client.get("/api/guests/id-card/110101199001011234", headers=auth_headers)
        assert r.status_code == 200
        assert r.json()["name"] == "Test Guest"

    async def test_get_guest_by_id_card_not_found(self, client, auth_headers):
        r = await client.get("/api/guests/id-card/999999999999999999", headers=auth_headers)
        assert r.status_code == 404


class TestBookingsAPI:
    @pytest_asyncio.fixture
    async def seed_booking(self, client, auth_headers, seed_data):
        rooms = (await client.get("/api/rooms", headers=auth_headers)).json()
        room = rooms[0]
        r = await client.post("/api/bookings", headers=auth_headers, json={
            "guest_name": "Booking Guest", "guest_id_card": "510112199010102020",
            "guest_phone": "13800000002", "room_id": room["id"],
            "source": "walk_in", "expected_check_in": "2026-12-01T14:00:00",
            "expected_check_out": "2026-12-03T12:00:00",
            "room_price": 198, "deposit": 200
        })
        assert r.status_code == 200
        return r.json()

    async def test_list_bookings(self, client, auth_headers):
        r = await client.get("/api/bookings", headers=auth_headers)
        assert r.status_code == 200

    async def test_create_booking(self, client, auth_headers, seed_booking):
        assert seed_booking["status"] == "confirmed"

    async def test_create_booking_new_guest(self, client, auth_headers, seed_data):
        rooms = (await client.get("/api/rooms", headers=auth_headers)).json()
        r = await client.post("/api/bookings", headers=auth_headers, json={
            "guest_name": "New Guest", "guest_id_card": "320102198005051234",
            "guest_phone": "13900000001", "room_id": rooms[1]["id"],
            "source": "walk_in", "expected_check_in": "2026-12-01T14:00:00",
            "expected_check_out": "2026-12-02T12:00:00",
            "room_price": 198, "deposit": 100
        })
        assert r.status_code == 200

    async def test_get_booking(self, client, auth_headers, seed_booking):
        r = await client.get(f"/api/bookings/{seed_booking['id']}", headers=auth_headers)
        assert r.status_code == 200

    async def test_check_in(self, client, auth_headers, seed_booking):
        r = await client.post(f"/api/bookings/{seed_booking['id']}/check-in",
                              headers=auth_headers, json={"payment_method": "cash"})
        assert r.status_code == 200

    async def test_check_in_no_show(self, client, auth_headers, seed_booking):
        r = await client.post(f"/api/bookings/{seed_booking['id']}/no-show",
                              headers=auth_headers)
        assert r.status_code == 200

    async def test_full_booking_cycle(self, client, auth_headers, seed_data):
        rooms = (await client.get("/api/rooms", headers=auth_headers)).json()
        room = rooms[0]

        r = await client.post("/api/bookings", headers=auth_headers, json={
            "guest_name": "Cycle Guest", "guest_id_card": "440102199501019876",
            "guest_phone": "13700000001", "room_id": room["id"],
            "source": "walk_in", "expected_check_in": "2026-12-01T14:00:00",
            "expected_check_out": "2026-12-02T12:00:00",
            "room_price": 198, "deposit": 200
        })
        assert r.status_code == 200
        booking = r.json()

        r = await client.get(f"/api/rooms/{room['id']}", headers=auth_headers)
        assert r.json()["status"] == "reserved"

        r = await client.post(f"/api/bookings/{booking['id']}/check-in",
                              headers=auth_headers, json={"payment_method": "wechat"})
        assert r.status_code == 200

        r = await client.get(f"/api/rooms/{room['id']}", headers=auth_headers)
        assert r.json()["status"] == "occupied"

        r = await client.post(f"/api/bookings/{booking['id']}/check-out",
                              headers=auth_headers, json={})
        assert r.status_code == 200

        r = await client.get(f"/api/rooms/{room['id']}", headers=auth_headers)
        assert r.json()["status"] == "dirty"


class TestCleaningAPI:
    async def test_list_tasks(self, client, auth_headers):
        r = await client.get("/api/cleaning/tasks", headers=auth_headers)
        assert r.status_code == 200

    async def test_complete_task_not_found(self, client, auth_headers):
        r = await client.post("/api/cleaning/tasks/nonexistent/complete",
                              headers=auth_headers, json={"cleaner_name": "test"})
        assert r.status_code == 400


class TestDashboardAPI:
    async def test_stats(self, client, auth_headers, seed_data):
        r = await client.get("/api/dashboard/stats", headers=auth_headers)
        assert r.status_code == 200
        data = r.json()
        assert "total_rooms" in data

    async def test_revenue_trend(self, client, auth_headers):
        r = await client.get("/api/dashboard/revenue-trend", headers=auth_headers)
        assert r.status_code == 200
        data = r.json()
        assert "days" in data
        assert "revenues" in data


class TestAlertsAPI:
    async def test_list_alerts(self, client, auth_headers):
        r = await client.get("/api/alerts", headers=auth_headers)
        assert r.status_code == 200

    async def test_list_alerts_filtered(self, client, auth_headers):
        r = await client.get("/api/alerts?resolved=false", headers=auth_headers)
        assert r.status_code == 200

    async def test_resolve_alert_not_found(self, client, auth_headers):
        r = await client.post("/api/alerts/nonexistent/resolve", headers=auth_headers)
        assert r.status_code == 200


class TestVisitorsAPI:
    async def test_list_visitors(self, client, auth_headers):
        r = await client.get("/api/visitors", headers=auth_headers)
        assert r.status_code == 200

    async def test_create_visitor(self, client, auth_headers, seed_data):
        rooms = (await client.get("/api/rooms", headers=auth_headers)).json()
        r = await client.post("/api/visitors", headers=auth_headers, json={
            "name": "Visitor 1", "id_card_number": "310102198001011234",
            "phone": "13600000001", "room_id": rooms[0]["id"],
            "visit_reason": "Visit friend"
        })
        assert r.status_code == 200
        assert r.json()["name"] == "Visitor 1"

    async def test_checkout_visitor(self, client, auth_headers, seed_data):
        rooms = (await client.get("/api/rooms", headers=auth_headers)).json()
        cr = await client.post("/api/visitors", headers=auth_headers, json={
            "name": "Visitor 2", "id_card_number": "310102198002021234",
            "phone": "13600000002", "room_id": rooms[0]["id"],
            "visit_reason": "Business"
        })
        visitor_id = cr.json()["id"]
        r = await client.post(f"/api/visitors/{visitor_id}/check-out", headers=auth_headers)
        assert r.status_code == 200


class TestSystemAPI:
    async def test_get_configs(self, client, auth_headers):
        r = await client.get("/api/system/configs", headers=auth_headers)
        assert r.status_code == 200

    async def test_update_config(self, client, auth_headers):
        r = await client.put("/api/system/configs/hotel_name", headers=auth_headers, json={
            "value": "Test Hotel"
        })
        assert r.status_code == 200


class TestSmartAPI:
    async def test_recommend_rooms(self, client, auth_headers, seed_data):
        r = await client.get("/api/smart/recommend-rooms", headers=auth_headers)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    async def test_recommend_rooms_with_type(self, client, auth_headers, seed_data):
        r = await client.get("/api/smart/recommend-rooms?room_type_code=STD_KING",
                             headers=auth_headers)
        assert r.status_code == 200


class TestSurveillanceAPI:
    async def test_get_trajectories(self, client, auth_headers):
        r = await client.get("/api/surveillance/trajectories", headers=auth_headers)
        assert r.status_code == 200

    async def test_get_camera_status(self, client, auth_headers):
        r = await client.get("/api/surveillance/cameras", headers=auth_headers)
        assert r.status_code == 200


class TestAuditAPI:
    async def test_list_audit_logs(self, client, auth_headers):
        r = await client.get("/api/audit/logs", headers=auth_headers)
        assert r.status_code == 200


class TestHealth:
    async def test_health(self, client):
        r = await client.get("/api/health")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "ok"
        assert "AutoHotel" in data["app"]
