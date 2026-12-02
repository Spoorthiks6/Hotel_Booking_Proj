from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from bson import ObjectId
from fastapi import HTTPException
from pymongo.database import Database

from app.ai.safety import strip_guest_identity
from app.services.ownership import assert_owns_hotel
from app.services.pricing import hotel_occupancy_for_night, quote_stay
from app.utils.dates import stay_nights, utc_midnight


def search_hotels(
    database: Database,
    city: str | None = None,
    check_in: date | None = None,
    check_out: date | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    query: dict[str, Any] = {}
    if city:
        query["location.city"] = {"$regex": city, "$options": "i"}
    hotels = list(database.hotels.find(query).limit(limit))
    results = []
    for hotel in hotels:
        rooms = list(database.rooms.find({"hotel": hotel["_id"], "isBlocked": {"$ne": True}}))
        if not rooms:
            continue
        nights = []
        if check_in is not None and check_out is not None:
            start = datetime.combine(check_in, time.min, tzinfo=timezone.utc)
            end = datetime.combine(check_out, time.min, tzinfo=timezone.utc)
            if end <= start:
                raise HTTPException(status_code=400, detail="Check-out must be after check-in")
            nights = stay_nights(start, end)
        available_count = 0
        price_range = [float(room["basePrice"]) for room in rooms]
        for room in rooms:
            if not nights:
                available_count += 1
                continue
            lock = database.roomdatelocks.find_one(
                {"room": room["_id"], "date": {"$in": nights}}
            )
            if lock is None:
                available_count += 1
        results.append(
            {
                "hotelId": str(hotel["_id"]),
                "name": hotel["name"],
                "city": (hotel.get("location") or {}).get("city"),
                "basePriceRange": {
                    "min": round(min(price_range), 2),
                    "max": round(max(price_range), 2),
                },
                "availableRooms": available_count if (check_in and check_out) else len(rooms),
                "totalRooms": len(rooms),
            }
        )
    return {"hotels": results, "count": len(results), "availabilityVerified": bool(check_in and check_out)}


def check_availability(
    database: Database,
    hotel_id: str,
    check_in: date,
    check_out: date,
    room_id: str | None = None,
) -> dict[str, Any]:
    if not ObjectId.is_valid(hotel_id):
        raise HTTPException(status_code=404, detail="Hotel not found")
    hotel_oid = ObjectId(hotel_id)
    if database.hotels.find_one({"_id": hotel_oid}, {"_id": 1}) is None:
        raise HTTPException(status_code=404, detail="Hotel not found")
    start = datetime.combine(check_in, time.min, tzinfo=timezone.utc)
    end = datetime.combine(check_out, time.min, tzinfo=timezone.utc)
    if end <= start:
        raise HTTPException(status_code=400, detail="Check-out must be after check-in")
    nights = stay_nights(start, end)
    query: dict[str, Any] = {"hotel": hotel_oid, "isBlocked": {"$ne": True}}
    if room_id:
        if not ObjectId.is_valid(room_id):
            raise HTTPException(status_code=404, detail="Room not found")
        query["_id"] = ObjectId(room_id)
    rooms = list(database.rooms.find(query))
    availability = []
    for room in rooms:
        locked = database.roomdatelocks.find_one(
            {"room": room["_id"], "date": {"$in": nights}},
            {"_id": 1},
        )
        availability.append(
            {
                "roomId": str(room["_id"]),
                "roomNumber": room["roomNumber"],
                "roomType": room["type"],
                "available": locked is None,
            }
        )
    return {
        "hotelId": hotel_id,
        "checkIn": check_in.isoformat(),
        "checkOut": check_out.isoformat(),
        "rooms": availability,
    }


def get_price(
    database: Database,
    hotel_id: str,
    room_id: str,
    check_in: date,
    check_out: date,
) -> dict[str, Any]:
    if not ObjectId.is_valid(hotel_id) or not ObjectId.is_valid(room_id):
        raise HTTPException(status_code=404, detail="Hotel or room not found")
    hotel_oid = ObjectId(hotel_id)
    room_oid = ObjectId(room_id)
    hotel = database.hotels.find_one({"_id": hotel_oid}, {"_id": 1})
    room = database.rooms.find_one({"_id": room_oid, "hotel": hotel_oid})
    if hotel is None or room is None:
        raise HTTPException(status_code=404, detail="Hotel or room not found")
    if room.get("isBlocked", False):
        return {
            "available": False,
            "priceVerified": False,
            "reason": "The room is currently blocked.",
        }
    start = datetime.combine(check_in, time.min, tzinfo=timezone.utc)
    end = datetime.combine(check_out, time.min, tzinfo=timezone.utc)
    if end <= start:
        raise HTTPException(status_code=400, detail="Check-out must be after check-in")
    nights = stay_nights(start, end)
    lock = database.roomdatelocks.find_one(
        {"room": room_oid, "date": {"$in": nights}},
        {"_id": 1},
    )
    if lock is not None:
        return {
            "available": False,
            "priceVerified": False,
            "reason": "The room is not available for at least one selected night.",
        }
    quote = quote_stay(database, hotel_oid, room_oid, float(room["basePrice"]), start, end)
    return {
        "available": True,
        "priceVerified": True,
        "roomId": room_id,
        "roomNumber": room["roomNumber"],
        "checkIn": check_in.isoformat(),
        "checkOut": check_out.isoformat(),
        "totalPrice": quote["totalPrice"],
        "pricePerNight": quote["pricePerNight"],
        "currency": hotel.get("currency", "INR"),
    }


def get_my_bookings(database: Database, user: dict[str, Any]) -> dict[str, Any]:
    if user["role"] != "customer":
        raise HTTPException(status_code=403, detail="Only customers can use get_my_bookings")
    bookings = list(database.bookings.find({"customer": user["_id"]}).sort("createdAt", -1).limit(25))
    safe = []
    for booking in bookings:
        room = database.rooms.find_one(
            {"_id": booking["room"]},
            {"roomNumber": 1, "type": 1},
        )
        hotel = database.hotels.find_one(
            {"_id": booking["hotel"]},
            {"name": 1},
        )
        item = strip_guest_identity(dict(booking))
        item["room"] = room
        item["hotel"] = hotel
        item.pop("customer", None)
        safe.append(
            {
                "bookingId": str(booking["_id"]),
                "hotel": hotel.get("name") if hotel else "Unknown",
                "room": room.get("roomNumber") if room else "Unknown",
                "checkIn": booking["checkIn"].isoformat(),
                "checkOut": booking["checkOut"].isoformat(),
                "status": booking["status"],
                "totalPrice": float(booking["totalPrice"]),
            }
        )
    return {"bookings": safe, "count": len(safe)}


def get_occupancy(
    database: Database,
    hotel_id: str,
    day: date,
    user: dict[str, Any],
) -> dict[str, Any]:
    hotel = assert_owns_hotel(database, hotel_id, user)
    night = datetime.combine(day, time.min, tzinfo=timezone.utc)
    occupancy = hotel_occupancy_for_night(database, hotel["_id"], night)
    return {
        "hotelId": str(hotel["_id"]),
        "date": day.isoformat(),
        **occupancy,
    }
