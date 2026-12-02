from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.database.mongo import get_database
from app.database.serialization import serialize
from app.schemas.reviews import ReviewCreate
from app.routers.hotels import hotel_reviews as get_hotel_reviews
from app.utils.auth import require_roles
from app.utils.dates import today_utc

router = APIRouter(prefix="/api/reviews", tags=["reviews"])


@router.get("/hotel/{hotel_id}")
def list_hotel_reviews(
    hotel_id: str,
    database: Database = Depends(get_database),
) -> list[dict]:
    return get_hotel_reviews(hotel_id, database)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_review(
    payload: ReviewCreate,
    user: dict = Depends(require_roles("customer")),
    database: Database = Depends(get_database),
) -> dict:
    if not ObjectId.is_valid(payload.bookingId):
        raise HTTPException(status_code=404, detail="Booking not found")
    booking = database.bookings.find_one({"_id": ObjectId(payload.bookingId)})
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking["customer"] != user["_id"]:
        raise HTTPException(status_code=403, detail="You can only review your own bookings")
    if booking["status"] == "cancelled":
        raise HTTPException(status_code=400, detail="Cannot review a cancelled booking")
    if booking["checkOut"] >= today_utc():
        raise HTTPException(status_code=400, detail="A review can only be submitted after the stay")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    review = {
        "hotel": booking["hotel"],
        "customer": user["_id"],
        "booking": booking["_id"],
        "rating": payload.rating,
        "comment": payload.comment,
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        result = database.reviews.insert_one(review)
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=409, detail="This booking has already been reviewed") from exc
    review["_id"] = result.inserted_id
    stats = list(
        database.reviews.aggregate(
            [
                {"$match": {"hotel": booking["hotel"]}},
                {"$group": {"_id": "$hotel", "avg": {"$avg": "$rating"}, "count": {"$sum": 1}}},
            ]
        )
    )
    if stats:
        database.hotels.update_one(
            {"_id": booking["hotel"]},
            {"$set": {"avgRating": round(stats[0]["avg"], 1), "reviewCount": stats[0]["count"]}},
        )
    return serialize(review)
