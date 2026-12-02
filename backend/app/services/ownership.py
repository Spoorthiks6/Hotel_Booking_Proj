from typing import Any

from bson import ObjectId
from fastapi import HTTPException
from pymongo.database import Database


def get_hotel(database: Database, hotel_id: str | ObjectId) -> dict[str, Any]:
    if not ObjectId.is_valid(hotel_id):
        raise HTTPException(status_code=404, detail="Hotel not found")
    hotel = database.hotels.find_one({"_id": ObjectId(hotel_id)})
    if hotel is None:
        raise HTTPException(status_code=404, detail="Hotel not found")
    return hotel


def assert_owns_hotel(
    database: Database,
    hotel_id: str | ObjectId,
    user: dict[str, Any],
) -> dict[str, Any]:
    hotel = get_hotel(database, hotel_id)
    if user["role"] != "admin" and hotel["owner"] != user["_id"]:
        raise HTTPException(status_code=403, detail="Not authorized for this hotel")
    return hotel
