from datetime import datetime, timedelta, timezone

from bson import ObjectId

from tests.conftest import register


def test_review_is_allowed_only_after_own_stay_and_once(api) -> None:
    client, database = api
    customer, token = register(client, "review-customer@example.com")
    hotel_id = ObjectId()
    room_id = ObjectId()
    booking_id = ObjectId()
    check_in = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
    check_out = check_in + timedelta(days=2)
    database.hotels.insert_one(
        {
            "_id": hotel_id,
            "name": "Review Hotel",
            "owner": ObjectId(),
            "location": {"city": "Test", "country": "Test"},
            "avgRating": 0,
            "reviewCount": 0,
        }
    )
    database.rooms.insert_one(
        {
            "_id": room_id,
            "hotel": hotel_id,
            "roomNumber": "301",
            "type": "double",
            "basePrice": 100,
            "capacity": 2,
            "isBlocked": False,
        }
    )
    database.bookings.insert_one(
        {
            "_id": booking_id,
            "room": room_id,
            "hotel": hotel_id,
            "customer": ObjectId(customer["id"]),
            "checkIn": check_in,
            "checkOut": check_out,
            "nights": 2,
            "totalPrice": 200,
            "status": "confirmed",
        }
    )
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"bookingId": str(booking_id), "rating": 5, "comment": "Great stay"}

    before_checkout = client.post("/api/reviews", headers=headers, json=payload)
    assert before_checkout.status_code == 400

    database.bookings.update_one(
        {"_id": booking_id},
        {
            "$set": {
                "checkIn": check_in - timedelta(days=4),
                "checkOut": check_in - timedelta(days=2),
            }
        },
    )
    reviewed = client.post("/api/reviews", headers=headers, json=payload)
    duplicate = client.post("/api/reviews", headers=headers, json=payload)

    assert reviewed.status_code == 201
    assert duplicate.status_code == 409
    assert database.hotels.find_one({"_id": hotel_id})["avgRating"] == 5
    assert database.hotels.find_one({"_id": hotel_id})["reviewCount"] == 1
