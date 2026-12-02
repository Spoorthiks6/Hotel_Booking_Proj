from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.database.mongo import get_database
from app.schemas.rooms import RoomBlockUpdate, RoomCreate, RoomPriceUpdate, RoomUpdate
from app.services.object_storage import (
    serialize_many_with_image_urls,
    serialize_with_image_urls,
    validate_image_references,
)
from app.services.ownership import assert_owns_hotel
from app.utils.auth import require_roles

router = APIRouter(prefix="/api", tags=["rooms"])


@router.post("/hotels/{hotel_id}/rooms", status_code=status.HTTP_201_CREATED)
def add_room(
    hotel_id: str,
    payload: RoomCreate,
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> dict:
    hotel = assert_owns_hotel(database, hotel_id, user)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    room = payload.model_dump()
    validate_image_references(room["images"], str(hotel["_id"]))
    room.update(
        {
            "hotel": hotel["_id"],
            "isBlocked": False,
            "blockReason": "",
            "createdAt": now,
            "updatedAt": now,
        }
    )
    try:
        result = database.rooms.insert_one(room)
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=409, detail="Room number already exists in this hotel") from exc
    room["_id"] = result.inserted_id
    return serialize_with_image_urls(room)


@router.get("/hotels/{hotel_id}/rooms")
def list_rooms(hotel_id: str, database: Database = Depends(get_database)) -> list[dict]:
    if not ObjectId.is_valid(hotel_id):
        raise HTTPException(status_code=404, detail="Hotel not found")
    rooms = database.rooms.find({"hotel": ObjectId(hotel_id)}).sort("roomNumber", 1)
    return serialize_many_with_image_urls(list(rooms))


def _get_room(database: Database, room_id: str) -> dict:
    if not ObjectId.is_valid(room_id):
        raise HTTPException(status_code=404, detail="Room not found")
    room = database.rooms.find_one({"_id": ObjectId(room_id)})
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")
    return room


@router.put("/rooms/{room_id}/price")
def change_price(
    room_id: str,
    payload: RoomPriceUpdate,
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> dict:
    room = _get_room(database, room_id)
    assert_owns_hotel(database, room["hotel"], user)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    database.rooms.update_one(
        {"_id": room["_id"]},
        {"$set": {"basePrice": payload.basePrice, "updatedAt": now}},
    )
    room.update({"basePrice": payload.basePrice, "updatedAt": now})
    return serialize_with_image_urls(room)


@router.put("/rooms/{room_id}/block")
def block_room(
    room_id: str,
    payload: RoomBlockUpdate,
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> dict:
    room = _get_room(database, room_id)
    assert_owns_hotel(database, room["hotel"], user)
    reason = (payload.blockReason or "Blocked by staff") if payload.isBlocked else ""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    database.rooms.update_one(
        {"_id": room["_id"]},
        {"$set": {"isBlocked": payload.isBlocked, "blockReason": reason, "updatedAt": now}},
    )
    room.update({"isBlocked": payload.isBlocked, "blockReason": reason, "updatedAt": now})
    return serialize_with_image_urls(room)


@router.put("/rooms/{room_id}")
def update_room(
    room_id: str,
    payload: RoomUpdate,
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> dict:
    room = _get_room(database, room_id)
    assert_owns_hotel(database, room["hotel"], user)
    updates = payload.model_dump(exclude_unset=True)
    if updates:
        if "images" in updates:
            validate_image_references(updates["images"] or [], str(room["hotel"]))
        updates["updatedAt"] = datetime.now(timezone.utc).replace(tzinfo=None)
        try:
            database.rooms.update_one({"_id": room["_id"]}, {"$set": updates})
        except DuplicateKeyError as exc:
            raise HTTPException(status_code=409, detail="Room number already exists in this hotel") from exc
        room.update(updates)
    return serialize_with_image_urls(room)
