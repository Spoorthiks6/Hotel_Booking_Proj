from datetime import datetime

from bson import ObjectId

from tests.conftest import assign_hotel_access, register


def test_room_mutations_advance_updated_at_for_incremental_analytics(api) -> None:
    client, database = api
    staff, token = register(client, "etl-room-staff@example.com", role="staff")
    hotel_id = ObjectId()
    room_id = ObjectId()
    old_updated_at = datetime(2000, 1, 1)
    database.hotels.insert_one(
        {
            "_id": hotel_id,
            "name": "ETL Hotel",
            "owner": ObjectId(staff["id"]),
            "location": {"city": "Test", "country": "Test"},
        }
    )
    assign_hotel_access(database, ObjectId(staff["id"]), hotel_id)
    database.rooms.insert_one(
        {
            "_id": room_id,
            "hotel": hotel_id,
            "roomNumber": "ETL-1",
            "type": "double",
            "basePrice": 100,
            "capacity": 2,
            "isBlocked": False,
            "blockReason": "",
            "updatedAt": old_updated_at,
        }
    )
    headers = {"Authorization": f"Bearer {token}"}

    price = client.put(
        f"/api/rooms/{room_id}/price",
        json={"basePrice": 125},
        headers=headers,
    )
    assert price.status_code == 200
    price_updated_at = database.rooms.find_one({"_id": room_id})["updatedAt"]
    assert price_updated_at > old_updated_at

    blocked = client.put(
        f"/api/rooms/{room_id}/block",
        json={"isBlocked": True, "blockReason": "maintenance"},
        headers=headers,
    )
    assert blocked.status_code == 200
    block_updated_at = database.rooms.find_one({"_id": room_id})["updatedAt"]
    assert block_updated_at >= price_updated_at

    changed = client.put(
        f"/api/rooms/{room_id}",
        json={"type": "suite"},
        headers=headers,
    )
    assert changed.status_code == 200
    room = database.rooms.find_one({"_id": room_id})
    assert room["type"] == "suite"
    assert room["updatedAt"] >= block_updated_at
