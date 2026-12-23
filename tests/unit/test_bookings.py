from datetime import datetime, timedelta, timezone

from bson import ObjectId

from tests.conftest import assign_hotel_access, register


def _hotel_and_room(database, owner_id):
    hotel_id = database.hotels.insert_one(
        {
            "name": "Test Hotel",
            "description": "",
            "location": {"city": "Test City", "country": "Test Country"},
            "owner": owner_id,
            "avgRating": 0,
            "reviewCount": 0,
        }
    ).inserted_id
    assign_hotel_access(database, owner_id, hotel_id)
    room_id = database.rooms.insert_one(
        {
            "hotel": hotel_id,
            "roomNumber": "101",
            "type": "double",
            "basePrice": 100,
            "capacity": 2,
            "isBlocked": False,
            "blockReason": "",
        }
    ).inserted_id
    return hotel_id, room_id


def _dates(offset=2):
    start = datetime.now(timezone.utc).date() + timedelta(days=offset)
    return start.isoformat(), (start + timedelta(days=2)).isoformat()


def test_booking_conflict_rolls_back_partial_date_locks(api) -> None:
    client, database = api
    customer, token = register(client, "customer@example.com")
    hotel_id, room_id = _hotel_and_room(database, ObjectId(customer["id"]))
    assert hotel_id
    first, second = _dates(3)

    successful = client.post(
        "/api/bookings",
        headers={"Authorization": f"Bearer {token}"},
        json={"roomId": str(room_id), "checkIn": first, "checkOut": second, "adults": 2},
    )
    assert successful.status_code == 201, successful.text
    assert successful.json()["booking"]["nights"] == 2
    assert database.roomdatelocks.count_documents({"room": room_id}) == 2

    overlap_start = (datetime.fromisoformat(first) - timedelta(days=1)).date().isoformat()
    conflict = client.post(
        "/api/bookings",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "roomId": str(room_id),
            "checkIn": overlap_start,
            "checkOut": second,
            "adults": 1,
        },
    )
    assert conflict.status_code == 409
    assert database.roomdatelocks.count_documents({"room": room_id}) == 2
    assert database.bookings.count_documents({"room": room_id}) == 1


def test_capacity_is_validated_and_cancel_releases_locks(api) -> None:
    client, database = api
    customer, token = register(client, "guest@example.com")
    hotel_id, room_id = _hotel_and_room(database, ObjectId(customer["id"]))
    assert hotel_id
    check_in, check_out = _dates(5)
    headers = {"Authorization": f"Bearer {token}"}

    too_many = client.post(
        "/api/bookings",
        headers=headers,
        json={"roomId": str(room_id), "checkIn": check_in, "checkOut": check_out, "adults": 2, "children": 1},
    )
    assert too_many.status_code == 400
    assert database.roomdatelocks.count_documents({}) == 0

    booked = client.post(
        "/api/bookings",
        headers=headers,
        json={"roomId": str(room_id), "checkIn": check_in, "checkOut": check_out, "adults": 1},
    )
    booking_id = booked.json()["booking"]["_id"]
    assert booked.status_code == 201
    assert database.roomdatelocks.count_documents({"booking": ObjectId(booking_id)}) == 2

    cancelled = client.put(f"/api/bookings/{booking_id}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert database.roomdatelocks.count_documents({"booking": ObjectId(booking_id)}) == 0

    replacement = client.post(
        "/api/bookings",
        headers=headers,
        json={"roomId": str(room_id), "checkIn": check_in, "checkOut": check_out, "adults": 1},
    )
    assert replacement.status_code == 201


def test_staff_cannot_manage_another_hotel(api) -> None:
    client, database = api
    _staff, staff_token = register(client, "staff@example.com", role="staff")
    owner, _ = register(client, "owner@example.com", role="staff")
    hotel_id, room_id = _hotel_and_room(database, ObjectId(owner["id"]))
    assert room_id
    denied = client.post(
        f"/api/hotels/{hotel_id}/rooms",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={"roomNumber": "202", "basePrice": 120, "capacity": 2},
    )
    assert denied.status_code == 403
