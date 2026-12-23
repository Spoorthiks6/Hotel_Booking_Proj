from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.database import Database

from app.database.mongo import get_database
from app.database.serialization import serialize
from app.schemas.hotels import HotelCreate, HotelUpdate
from app.services.object_storage import (
    serialize_many_with_image_urls,
    serialize_with_image_urls,
    validate_image_references,
)
from app.services.ownership import assert_owns_hotel
from app.services.pricing import quote_stay
from app.utils.auth import require_roles
from app.utils.dates import stay_nights, today_utc, utc_midnight

router = APIRouter(prefix="/api/hotels", tags=["hotels"])


def _validate_stay(check_in_value: str | None, check_out_value: str | None):
    if bool(check_in_value) != bool(check_out_value):
        raise HTTPException(status_code=400, detail="checkIn and checkOut must be provided together")
    if not check_in_value:
        return None, None
    check_in = utc_midnight(check_in_value, "checkIn")
    check_out = utc_midnight(check_out_value, "checkOut")
    if check_in < today_utc() or check_out < today_utc():
        raise HTTPException(status_code=400, detail="Dates cannot be before today")
    nights = stay_nights(check_in, check_out)
    return check_in, (check_out, nights)


def _available_room_ids(database: Database, room_ids: list[ObjectId], nights: list) -> set[ObjectId]:
    if not room_ids or not nights:
        return set(room_ids)
    locks = database.roomdatelocks.find(
        {"room": {"$in": room_ids}, "date": {"$in": nights}},
        {"room": 1},
    )
    locked = {lock["room"] for lock in locks}
    return set(room_ids) - locked


@router.get("")
def search_hotels(
    city: str | None = None,
    minPrice: float | None = Query(default=None, ge=0),
    maxPrice: float | None = Query(default=None, ge=0),
    checkIn: str | None = None,
    checkOut: str | None = None,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    sort: str = Query(default="recent", pattern="^(recent|price_asc|price_desc|rating)$"),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    check_in, stay = _validate_stay(checkIn, checkOut)
    if minPrice is not None and maxPrice is not None and minPrice > maxPrice:
        raise HTTPException(status_code=400, detail="minPrice must be no greater than maxPrice")
    hotel_filter = {}
    if city:
        hotel_filter["location.city"] = {"$regex": city, "$options": "i"}
    hotels = list(database.hotels.find(hotel_filter).sort("createdAt", -1))
    results = []
    for hotel in hotels:
        rooms = list(database.rooms.find({"hotel": hotel["_id"], "isBlocked": {"$ne": True}}))
        if not rooms:
            continue
        prices = [float(room["basePrice"]) for room in rooms]
        lower, upper = min(prices), max(prices)
        if minPrice is not None and upper < minPrice:
            continue
        if maxPrice is not None and lower > maxPrice:
            continue
        available = rooms
        if check_in and stay:
            _, nights = stay
            available_ids = _available_room_ids(database, [r["_id"] for r in rooms], nights)
            available = [room for room in rooms if room["_id"] in available_ids]
            if not available:
                continue
        results.append(
            {
                **hotel,
                "priceRange": {"min": lower, "max": upper},
                "totalRooms": len(rooms),
                "availableRooms": len(available),
            }
        )
    if sort == "price_asc":
        results.sort(key=lambda item: item["priceRange"]["min"])
    elif sort == "price_desc":
        results.sort(key=lambda item: item["priceRange"]["min"], reverse=True)
    elif sort == "rating":
        results.sort(key=lambda item: item.get("avgRating", 0), reverse=True)
    total = len(results)
    start = (page - 1) * limit
    return {
        "total": total,
        "page": page,
        "limit": limit,
        "hotels": serialize_many_with_image_urls(results[start : start + limit]),
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_hotel(
    payload: HotelCreate,
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> dict:
    now = today_utc()
    hotel = payload.model_dump()
    validate_image_references(hotel["images"], None)
    hotel["owner"] = user["_id"]
    hotel.update({"avgRating": 0.0, "reviewCount": 0, "createdAt": now, "updatedAt": now})
    result = database.hotels.insert_one(hotel)
    hotel["_id"] = result.inserted_id
    if user["role"] == "staff":
        database["staff_hotel_assignments"].update_one(
            {"staffUserId": user["_id"], "hotelId": result.inserted_id},
            {
                "$setOnInsert": {
                    "assignedByUserId": user["_id"],
                    "source": "self_created_hotel",
                    "createdAt": now,
                }
            },
            upsert=True,
        )
        if not user.get("hotel"):
            database.users.update_one(
                {"_id": user["_id"]},
                {"$set": {"hotel": result.inserted_id}},
            )
    return serialize_with_image_urls(hotel)


@router.get("/{hotel_id}/availability")
def hotel_availability(
    hotel_id: str,
    checkIn: str,
    checkOut: str,
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    if not ObjectId.is_valid(hotel_id):
        raise HTTPException(status_code=404, detail="Hotel not found")
    hotel_oid = ObjectId(hotel_id)
    if database.hotels.find_one({"_id": hotel_oid}, {"_id": 1}) is None:
        raise HTTPException(status_code=404, detail="Hotel not found")
    check_in, stay = _validate_stay(checkIn, checkOut)
    assert check_in is not None and stay is not None
    check_out, nights = stay
    rooms = list(database.rooms.find({"hotel": hotel_oid}))
    available = _available_room_ids(
        database,
        [room["_id"] for room in rooms if not room.get("isBlocked", False)],
        nights,
    )
    pricing, availability = {}, {}
    for room in rooms:
        is_available = not room.get("isBlocked", False) and room["_id"] in available
        key = str(room["_id"])
        availability[key] = is_available
        pricing[key] = (
            quote_stay(database, hotel_oid, room["_id"], float(room["basePrice"]), check_in, check_out)["totalPrice"]
            if is_available
            else float(room["basePrice"]) * len(nights)
        )
    return {"pricing": pricing, "availability": availability}


@router.get("/{hotel_id}")
def get_hotel(
    hotel_id: str,
    checkIn: str | None = None,
    checkOut: str | None = None,
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    if not ObjectId.is_valid(hotel_id):
        raise HTTPException(status_code=404, detail="Hotel not found")
    hotel_oid = ObjectId(hotel_id)
    hotel = database.hotels.find_one({"_id": hotel_oid})
    if hotel is None:
        raise HTTPException(status_code=404, detail="Hotel not found")
    check_in, stay = _validate_stay(checkIn, checkOut)
    rooms = list(database.rooms.find({"hotel": hotel_oid}).sort("roomNumber", 1))
    if check_in is not None and stay is not None:
        check_out, nights = stay
        available_ids = _available_room_ids(database, [room["_id"] for room in rooms], nights)
        for room in rooms:
            available = not room.get("isBlocked", False) and room["_id"] in available_ids
            room["available"] = available
            room["quote"] = (
                quote_stay(database, hotel_oid, room["_id"], float(room["basePrice"]), check_in, check_out)
                if available
                else None
            )
    return {
        "hotel": serialize_with_image_urls(hotel),
        "rooms": serialize_many_with_image_urls(rooms),
    }


@router.put("/{hotel_id}")
def update_hotel(
    hotel_id: str,
    payload: HotelUpdate,
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> dict:
    hotel = assert_owns_hotel(database, hotel_id, user)
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return serialize_with_image_urls(hotel)
    if "images" in updates:
        validate_image_references(updates["images"] or [], str(hotel["_id"]))
    updates["updatedAt"] = today_utc()
    database.hotels.update_one({"_id": hotel["_id"]}, {"$set": updates})
    hotel.update(updates)
    return serialize_with_image_urls(hotel)


@router.get("/{hotel_id}/reviews")
def hotel_reviews(hotel_id: str, database: Database = Depends(get_database)) -> list[dict]:
    if not ObjectId.is_valid(hotel_id):
        raise HTTPException(status_code=404, detail="Hotel not found")
    if database.hotels.find_one({"_id": ObjectId(hotel_id)}, {"_id": 1}) is None:
        raise HTTPException(status_code=404, detail="Hotel not found")
    reviews = list(database.reviews.find({"hotel": ObjectId(hotel_id)}).sort("createdAt", -1))
    for review in reviews:
        customer = database.users.find_one({"_id": review["customer"]}, {"name": 1})
        review["customer"] = customer
    return serialize(reviews)
