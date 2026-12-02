from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.database import Database

from app.database.mongo import get_database
from app.database.serialization import serialize
from app.schemas.bookings import BookingCreate
from app.services.bookings import cancel_booking, create_booking
from app.services.ownership import assert_owns_hotel
from app.utils.auth import get_current_user, require_roles
from app.utils.dates import utc_midnight

router = APIRouter(prefix="/api/bookings", tags=["bookings"])


def _populate_booking(
    database: Database,
    booking: dict[str, Any],
    include_customer_email: bool = False,
) -> dict[str, Any]:
    room = database.rooms.find_one(
        {"_id": booking["room"]},
        {"roomNumber": 1, "type": 1, "capacity": 1},
    )
    hotel = database.hotels.find_one(
        {"_id": booking["hotel"]},
        {"name": 1, "location": 1},
    )
    customer = database.users.find_one(
        {"_id": booking["customer"]},
        {"name": 1, "email": 1},
    )
    booking = dict(booking)
    booking["room"] = room
    booking["hotel"] = hotel
    if customer and not include_customer_email:
        customer.pop("email", None)
    booking["customer"] = customer
    return serialize(booking)


@router.post("", status_code=status.HTTP_201_CREATED)
def post_booking(
    payload: BookingCreate,
    user: dict = Depends(require_roles("customer")),
    database: Database = Depends(get_database),
) -> dict:
    return create_booking(
        database,
        user,
        payload.roomId,
        payload.checkIn,
        payload.checkOut,
        payload.adults,
        payload.children,
    )


@router.get("/me")
def my_bookings(
    user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> list[dict]:
    bookings = database.bookings.find({"customer": user["_id"]}).sort("createdAt", -1)
    return [_populate_booking(database, booking) for booking in bookings]


@router.put("/{booking_id}/cancel")
def put_cancel_booking(
    booking_id: str,
    user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    return cancel_booking(database, booking_id, user)


@router.get("/hotel/{hotel_id}")
def hotel_bookings(
    hotel_id: str,
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=100),
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> dict:
    hotel = assert_owns_hotel(database, hotel_id, user)
    allowed_statuses = {"confirmed", "cancelled", "completed"}
    if status_filter and status_filter not in allowed_statuses:
        raise HTTPException(status_code=400, detail="Invalid booking status")
    query: dict[str, Any] = {"hotel": hotel["_id"]}
    if status_filter:
        query["status"] = status_filter
    matching = []
    for booking in database.bookings.find(query).sort("createdAt", -1):
        customer = database.users.find_one(
            {"_id": booking["customer"]},
            {"name": 1, "email": 1},
        ) or {}
        if search and search.casefold() not in (
            str(customer.get("name", "")) + " " + str(customer.get("email", ""))
        ).casefold():
            continue
        matching.append(_populate_booking(database, booking, include_customer_email=True))
    start = (page - 1) * limit
    return matching[start : start + limit]


@router.get("/hotel/{hotel_id}/calendar")
def hotel_calendar(
    hotel_id: str,
    from_date: str = Query(alias="from"),
    to_date: str = Query(alias="to"),
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> dict:
    hotel = assert_owns_hotel(database, hotel_id, user)
    start = utc_midnight(from_date, "from")
    end = utc_midnight(to_date, "to")
    if end < start:
        raise HTTPException(status_code=400, detail="Invalid calendar date range")
    if (end - start).days > 90:
        raise HTTPException(status_code=400, detail="Calendar range cannot exceed 90 days")
    rooms = list(database.rooms.find({"hotel": hotel["_id"]}).sort("roomNumber", 1))
    room_ids = [room["_id"] for room in rooms]
    locks = database.roomdatelocks.find(
        {"room": {"$in": room_ids}, "date": {"$gte": start, "$lte": end}}
    )
    lock_map = {}
    for lock in locks:
        booking = database.bookings.find_one(
            {"_id": lock["booking"]},
            {"customer": 1, "status": 1, "checkIn": 1, "checkOut": 1, "totalPrice": 1},
        )
        lock_map[(lock["room"], lock["date"])] = serialize(
            {"bookingId": lock["booking"], **(booking or {})}
        )
    dates = [start + timedelta(days=offset) for offset in range((end - start).days + 1)]
    calendar = []
    for room in rooms:
        calendar.append(
            {
                "room": serialize(
                    {
                        "_id": room["_id"],
                        "roomNumber": room["roomNumber"],
                        "type": room["type"],
                        "isBlocked": room.get("isBlocked", False),
                        "blockReason": room.get("blockReason", ""),
                    }
                ),
                "dates": [
                    {
                        "date": serialize(night),
                        "booking": lock_map.get((room["_id"], night)),
                    }
                    for night in dates
                ],
            }
        )
    return {"dates": serialize(dates), "calendar": calendar}
