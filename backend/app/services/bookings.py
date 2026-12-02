from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import HTTPException
from pymongo.database import Database
from pymongo.errors import BulkWriteError, DuplicateKeyError, PyMongoError
from pymongo import ReturnDocument

from app.database.serialization import serialize
from app.services.pricing import quote_stay
from app.utils.dates import stay_nights, today_utc, utc_midnight


def create_booking(
    database: Database,
    user: dict[str, Any],
    room_id: str,
    check_in_value: str,
    check_out_value: str,
    adults: int,
    children: int,
) -> dict[str, Any]:
    if not ObjectId.is_valid(room_id):
        raise HTTPException(status_code=404, detail="Room not found")
    check_in = utc_midnight(check_in_value, "checkIn")
    check_out = utc_midnight(check_out_value, "checkOut")
    if check_in < today_utc() or check_out < today_utc():
        raise HTTPException(status_code=400, detail="Booking dates cannot be before today")
    nights = stay_nights(check_in, check_out)
    room = database.rooms.find_one({"_id": ObjectId(room_id)})
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")
    if room.get("isBlocked", False):
        raise HTTPException(status_code=409, detail="Room is currently blocked and not bookable")
    if adults + children > int(room.get("capacity", 2)):
        raise HTTPException(status_code=400, detail="Guest count exceeds room capacity")
    hotel = database.hotels.find_one({"_id": room["hotel"]})
    if hotel is None:
        raise HTTPException(status_code=404, detail="Hotel not found")

    quote = quote_stay(database, room["hotel"], room["_id"], float(room["basePrice"]), check_in, check_out)
    booking_id = ObjectId()
    locks = [
        {"room": room["_id"], "date": night, "booking": booking_id}
        for night in nights
    ]
    try:
        database.roomdatelocks.insert_many(locks, ordered=True)
    except (BulkWriteError, DuplicateKeyError) as exc:
        database.roomdatelocks.delete_many({"booking": booking_id})
        duplicate = isinstance(exc, DuplicateKeyError) or any(
            error.get("code") == 11000
            for error in (getattr(exc, "details", None) or {}).get("writeErrors", [])
        )
        if duplicate:
            raise HTTPException(
                status_code=409,
                detail="Room is not available for the selected dates (overlaps an existing booking)",
            ) from exc
        raise
    except PyMongoError:
        database.roomdatelocks.delete_many({"booking": booking_id})
        raise

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    booking = {
        "_id": booking_id,
        "room": room["_id"],
        "hotel": room["hotel"],
        "customer": user["_id"],
        "checkIn": check_in,
        "checkOut": check_out,
        "nights": len(nights),
        "adults": adults,
        "children": children,
        "basePrice": room["basePrice"],
        "pricePerNight": quote["pricePerNight"],
        "nightlyPrices": [night["price"] for night in quote["breakdown"]],
        "totalPrice": quote["totalPrice"],
        "status": "confirmed",
        "cancelledAt": None,
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        database.bookings.insert_one(booking)
    except PyMongoError:
        database.roomdatelocks.delete_many({"booking": booking_id})
        raise
    return {
        "booking": serialize(booking),
        "hotel": hotel["name"],
        "priceBreakdown": serialize(quote["breakdown"]),
    }


def cancel_booking(
    database: Database,
    booking_id: str,
    user: dict[str, Any],
) -> dict[str, Any]:
    if not ObjectId.is_valid(booking_id):
        raise HTTPException(status_code=404, detail="Booking not found")
    booking = database.bookings.find_one({"_id": ObjectId(booking_id)})
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    is_customer = booking["customer"] == user["_id"]
    is_admin = user["role"] == "admin"
    is_staff_owner = (
        user["role"] == "staff"
        and database.hotels.find_one({"_id": booking["hotel"], "owner": user["_id"]}) is not None
    )
    if not (is_customer or is_admin or is_staff_owner):
        raise HTTPException(status_code=403, detail="Not authorized to cancel this booking")
    if booking["status"] == "cancelled":
        raise HTTPException(status_code=400, detail="Booking is already cancelled")

    cancelled_at = datetime.now(timezone.utc).replace(tzinfo=None)
    updated = database.bookings.find_one_and_update(
        {"_id": booking["_id"], "status": {"$ne": "cancelled"}},
        {"$set": {"status": "cancelled", "cancelledAt": cancelled_at, "updatedAt": cancelled_at}},
        return_document=ReturnDocument.AFTER,
    )
    if updated is None:
        raise HTTPException(status_code=400, detail="Booking is already cancelled")
    database.roomdatelocks.delete_many({"booking": booking["_id"]})
    return serialize(updated)
