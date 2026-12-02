from datetime import datetime

import mongomock
import pytest
from pymongo.errors import DuplicateKeyError

from app.database.mongo import create_indexes


def test_indexes_keep_mongoose_collection_names_and_reuse_legacy_index() -> None:
    database = mongomock.MongoClient().hotel_booking_test
    locks = database.roomdatelocks
    locks.create_index([("room", 1), ("date", 1)], unique=True, name="room_1_date_1")

    create_indexes(database)

    indexes = locks.index_information()
    assert indexes["room_1_date_1"]["unique"] is True
    assert "room_1_date_1" in indexes
    assert "room_date_locks" not in database.list_collection_names()
    assert "priceoverrides" in database.list_collection_names()


def test_unique_room_date_index_rejects_duplicate_night(api) -> None:
    _, database = api
    room_id = database.rooms.insert_one({"roomNumber": "1"}).inserted_id
    booking_id = database.bookings.insert_one({"status": "confirmed"}).inserted_id
    date = datetime(2030, 1, 1)

    database.roomdatelocks.insert_one({"room": room_id, "date": date, "booking": booking_id})
    with pytest.raises(DuplicateKeyError):
        database.roomdatelocks.insert_one(
            {"room": room_id, "date": date, "booking": booking_id}
        )
