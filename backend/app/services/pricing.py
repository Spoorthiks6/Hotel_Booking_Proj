from datetime import datetime
from typing import Any

from bson import ObjectId
from pymongo.database import Database

from app.utils.dates import stay_nights


def price_multiplier_for_occupancy(occupancy_pct: float) -> float:
    if occupancy_pct > 90:
        return 1.50
    if occupancy_pct >= 70:
        return 1.25
    if occupancy_pct >= 40:
        return 1.10
    return 1.00


def calculate_dynamic_price(base_price: float, occupancy_pct: float) -> float:
    return round(max(0.0, base_price) * price_multiplier_for_occupancy(occupancy_pct), 2)


def hotel_occupancy_for_night(
    database: Database,
    hotel_id: ObjectId,
    night: datetime,
) -> dict[str, int | float]:
    rooms = list(database.rooms.find({"hotel": hotel_id, "isBlocked": False}, {"_id": 1}))
    room_ids = [room["_id"] for room in rooms]
    if not room_ids:
        return {"occupancyPct": 0.0, "totalRooms": 0, "bookedRooms": 0}
    booked = database.roomdatelocks.count_documents(
        {"room": {"$in": room_ids}, "date": night}
    )
    return {
        "occupancyPct": booked / len(room_ids) * 100,
        "totalRooms": len(room_ids),
        "bookedRooms": booked,
    }


def quote_stay(
    database: Database,
    hotel_id: ObjectId,
    room_id: ObjectId,
    base_price: float,
    check_in: datetime,
    check_out: datetime,
) -> dict[str, Any]:
    nights = stay_nights(check_in, check_out)
    breakdown = []
    total = 0.0
    for night in nights:
        occupancy = hotel_occupancy_for_night(database, hotel_id, night)
        multiplier = price_multiplier_for_occupancy(float(occupancy["occupancyPct"]))
        nightly_price = base_price * multiplier
        overrides = list(
            database.priceoverrides.find(
                {
                    "hotel": hotel_id,
                    "room": {"$in": [room_id, None]},
                    "startDate": {"$lte": night},
                    "endDate": {"$gte": night},
                }
            ).sort([("room", -1), ("createdAt", -1)])
        )
        override = overrides[0] if overrides else None
        if override is not None:
            if override["adjustmentType"] == "percentage":
                nightly_price *= 1 + float(override["value"]) / 100
            else:
                nightly_price += float(override["value"])
        nightly_price = round(max(nightly_price, 0), 2)
        breakdown.append(
            {
                "date": night,
                "occupancyPct": round(float(occupancy["occupancyPct"])),
                "multiplier": multiplier,
                "manualOverride": (
                    {
                        "type": override["adjustmentType"],
                        "value": override["value"],
                        "reason": override.get("reason", ""),
                    }
                    if override
                    else None
                ),
                "price": nightly_price,
            }
        )
        total += nightly_price
    return {
        "nights": len(nights),
        "breakdown": breakdown,
        "pricePerNight": round(total / len(nights), 2) if nights else base_price,
        "totalPrice": round(total, 2),
    }
