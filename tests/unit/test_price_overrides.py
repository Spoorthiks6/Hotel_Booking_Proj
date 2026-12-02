from datetime import datetime, timedelta, timezone

from bson import ObjectId

from app.services.pricing import quote_stay


def test_quote_prices_each_night_and_room_override_beats_hotel_override(api) -> None:
    _, database = api
    hotel_id = ObjectId()
    database.hotels.insert_one(
        {
            "_id": hotel_id,
            "name": "Pricing Hotel",
            "owner": ObjectId(),
            "location": {"city": "Test", "country": "Test"},
        }
    )
    target_room_id = ObjectId()
    other_room_ids = [ObjectId() for _ in range(4)]
    for room_id in [target_room_id, *other_room_ids]:
        database.rooms.insert_one(
            {
                "_id": room_id,
                "hotel": hotel_id,
                "roomNumber": str(room_id),
                "basePrice": 100,
                "capacity": 2,
                "isBlocked": False,
            }
        )
    first_night = (
        datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
        + timedelta(days=5)
    )
    for room_id in other_room_ids[:2]:
        database.roomdatelocks.insert_one(
            {"room": room_id, "date": first_night, "booking": ObjectId()}
        )
    database.priceoverrides.insert_one(
        {
            "hotel": hotel_id,
            "room": None,
            "startDate": first_night,
            "endDate": first_night,
            "adjustmentType": "fixed",
            "value": 500,
            "createdAt": first_night,
        }
    )
    database.priceoverrides.insert_one(
        {
            "hotel": hotel_id,
            "room": target_room_id,
            "startDate": first_night,
            "endDate": first_night,
            "adjustmentType": "percentage",
            "value": 50,
            "createdAt": first_night,
        }
    )

    quote = quote_stay(
        database,
        hotel_id,
        target_room_id,
        100,
        first_night,
        first_night + timedelta(days=2),
    )

    assert quote["nights"] == 2
    assert quote["breakdown"][0]["occupancyPct"] == 40
    assert quote["breakdown"][0]["multiplier"] == 1.1
    assert quote["breakdown"][0]["price"] == 165
    assert quote["breakdown"][1]["price"] == 100
    assert quote["totalPrice"] == 265
