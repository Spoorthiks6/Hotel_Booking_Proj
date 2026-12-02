from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.database import Database

from app.database.mongo import get_database
from app.database.serialization import serialize
from app.schemas.price_overrides import PriceOverrideCreate
from app.services.ownership import assert_owns_hotel
from app.utils.auth import require_roles
from app.utils.dates import today_utc, utc_midnight

router = APIRouter(prefix="/api/price-overrides", tags=["price-overrides"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_override(
    payload: PriceOverrideCreate,
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> dict:
    hotel = assert_owns_hotel(database, payload.hotelId, user)
    start = utc_midnight(payload.startDate, "startDate")
    end = utc_midnight(payload.endDate, "endDate")
    if start < today_utc():
        raise HTTPException(status_code=400, detail="Price override cannot start before today")
    if end < start:
        raise HTTPException(status_code=400, detail="endDate must be on or after startDate")
    if payload.adjustmentType == "percentage" and payload.value > 500:
        raise HTTPException(status_code=400, detail="Percentage adjustment cannot exceed 500")
    room_id = None
    if payload.roomId:
        if not ObjectId.is_valid(payload.roomId):
            raise HTTPException(status_code=404, detail="Room not found")
        room_id = ObjectId(payload.roomId)
        room = database.rooms.find_one({"_id": room_id})
        if room is None:
            raise HTTPException(status_code=404, detail="Room not found")
        if room["hotel"] != hotel["_id"]:
            raise HTTPException(status_code=403, detail="Room does not belong to this hotel")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    override = {
        "hotel": hotel["_id"],
        "room": room_id,
        "startDate": start,
        "endDate": end,
        "adjustmentType": payload.adjustmentType,
        "value": payload.value,
        "reason": payload.reason,
        "createdBy": user["_id"],
        "createdAt": now,
        "updatedAt": now,
    }
    result = database.priceoverrides.insert_one(override)
    override["_id"] = result.inserted_id
    return serialize(override)


@router.get("/hotel/{hotel_id}")
def list_overrides(
    hotel_id: str,
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> list[dict]:
    hotel = assert_owns_hotel(database, hotel_id, user)
    overrides = list(
        database.priceoverrides.find({"hotel": hotel["_id"]}).sort(
            [("startDate", 1), ("createdAt", -1)]
        )
    )
    for override in overrides:
        if override.get("room"):
            override["room"] = database.rooms.find_one(
                {"_id": override["room"]},
                {"roomNumber": 1, "type": 1},
            )
    return serialize(overrides)


@router.delete("/{override_id}")
def delete_override(
    override_id: str,
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> dict:
    if not ObjectId.is_valid(override_id):
        raise HTTPException(status_code=404, detail="Price override not found")
    override = database.priceoverrides.find_one({"_id": ObjectId(override_id)})
    if override is None:
        raise HTTPException(status_code=404, detail="Price override not found")
    assert_owns_hotel(database, override["hotel"], user)
    database.priceoverrides.delete_one({"_id": override["_id"]})
    return {"message": "Price override deleted"}
