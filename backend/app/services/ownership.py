from typing import Any

from bson import ObjectId
from fastapi import HTTPException
from pymongo.database import Database


def has_all_hotels_access(user: dict[str, Any]) -> bool:
    return user["role"] in {"admin", "head_admin"} or (
        user["role"] == "staff" and user.get("allHotelsAccess") is True
    )


def accessible_hotel_ids(
    database: Database,
    user: dict[str, Any],
) -> list[ObjectId]:
    if has_all_hotels_access(user):
        return [hotel["_id"] for hotel in database.hotels.find({}, {"_id": 1})]
    if user["role"] != "staff":
        return []

    return list(
        database["staff_hotel_assignments"].distinct(
            "hotelId",
            {"staffUserId": user["_id"], "isActive": {"$ne": False}},
        )
    )


def accessible_hotels(database: Database, user: dict[str, Any]) -> list[dict[str, Any]]:
    if has_all_hotels_access(user):
        return list(database.hotels.find({}))
    hotel_ids = accessible_hotel_ids(database, user)
    if not hotel_ids:
        return []
    return list(database.hotels.find({"_id": {"$in": hotel_ids}}))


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
    if not has_all_hotels_access(user):
        assigned = database["staff_hotel_assignments"].find_one(
            {
                "staffUserId": user["_id"],
                "hotelId": hotel["_id"],
                "isActive": {"$ne": False},
            },
            {"_id": 1},
        )
        if user["role"] != "staff" or assigned is None:
            raise HTTPException(status_code=403, detail="Not authorized for this hotel")
    return hotel
