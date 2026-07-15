"""客人管理服务"""
from sqlalchemy import select, update, or_
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Guest, Gender

async def get_guest(db: AsyncSession, guest_id: str):
    result = await db.execute(select(Guest).where(Guest.id == guest_id))
    return result.scalar_one_or_none()

async def get_guest_by_id_card(db: AsyncSession, id_card: str):
    result = await db.execute(select(Guest).where(Guest.id_card_number == id_card))
    return result.scalar_one_or_none()

async def search_guests(db: AsyncSession, keyword: str):
    q = select(Guest).where(
        or_(Guest.name.contains(keyword),
            Guest.id_card_number.contains(keyword),
            Guest.phone.contains(keyword))
    ).limit(20)
    result = await db.execute(q)
    return result.scalars().all()

async def create_or_get_guest(db: AsyncSession, name: str, id_card: str,
                               phone: str = "", gender: Gender = Gender.UNKNOWN,
                               face_encoding: str = "", face_image_path: str = "") -> Guest:
    guest = await get_guest_by_id_card(db, id_card)
    if guest:
        if phone: guest.phone = phone
        if face_encoding: guest.face_encoding = face_encoding
        if face_image_path: guest.face_image_path = face_image_path
        await db.commit()
        return guest
    guest = Guest(name=name, id_card_number=id_card, phone=phone,
                  gender=gender, face_encoding=face_encoding,
                  face_image_path=face_image_path)
    db.add(guest)
    await db.commit()
    await db.refresh(guest)
    return guest

async def get_blacklisted_guests(db: AsyncSession):
    result = await db.execute(select(Guest).where(Guest.is_blacklisted == True))
    return result.scalars().all()

async def set_blacklist(db: AsyncSession, guest_id: str, reason: str):
    await db.execute(update(Guest).where(Guest.id == guest_id).values(
        is_blacklisted=True, blacklist_reason=reason
    ))
    await db.commit()
async def update_guest(db: AsyncSession, guest_id: str, data: dict):
    await db.execute(update(Guest).where(Guest.id == guest_id).values(**data))
    await db.commit()
