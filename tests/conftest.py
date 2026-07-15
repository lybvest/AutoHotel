"""???? fixtures"""
import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.core.database import Base
from app.models.models import *
from app.core.security import hash_password

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture
async def db_session():
    """????????????"""
    engine = create_async_engine(TEST_DB_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest.fixture
async def db_with_rooms(db_session: AsyncSession):
    """?????????????"""
    # ????
    rt = RoomType(id="rt1", name="?????", code="STD_KING", base_price=198, capacity=2)
    db_session.add(rt)
    await db_session.flush()

    # ????
    for i in range(1, 6):
        room = Room(
            room_number=f"30{i}",
            floor=3,
            room_type_id="rt1",
            status=RoomStatus.AVAILABLE,
        )
        db_session.add(room)
    await db_session.commit()
    return db_session


@pytest.fixture
async def db_with_guest(db_with_rooms: AsyncSession):
    """????????"""
    guest = Guest(
        name="????",
        id_card_number="110101199001011234",
        gender=Gender.MALE,
        phone="13800000001",
    )
    db_with_rooms.add(guest)
    await db_with_rooms.commit()
    return db_with_rooms


@pytest.fixture
async def admin_user(db_session: AsyncSession):
    """???????"""
    staff = Staff(
        username="admin",
        password_hash=hash_password("admin123"),
        display_name="???",
        role="admin",
    )
    db_session.add(staff)
    await db_session.commit()
    return staff
