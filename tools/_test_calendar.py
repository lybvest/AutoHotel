import asyncio
from app.api.calendar_api import room_calendar
from app.core.database import init_db, async_session

async def test():
    await init_db()
    async with async_session() as db:
        r = await room_calendar("2026-07-14", "2026-07-20", db)
        print("rooms:", len(r["rooms"]))
        for room in r["rooms"]:
            if room["room_number"] == "301":
                for d, s in room["dates"].items():
                    print(f"  {d}: {s}")
                break

asyncio.run(test())
