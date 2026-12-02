from contextlib import nullcontext
from datetime import datetime, timedelta, timezone

import mongomock
from bson import ObjectId

from app.database.mongo import create_indexes
from app.services.analytics_etl import (
    INSERT_NIGHT,
    UPSERT_BOOKING,
    UPSERT_ROOM,
    incremental_query,
    sync_analytics,
)


class FakeResult:
    def __init__(self, row=None):
        self.row = row

    def fetchone(self):
        return self.row


class FakePostgresConnection:
    def __init__(self):
        self.state = {}
        self.bookings = []
        self.rooms = []
        self.nights = []

    def transaction(self):
        return nullcontext()

    def execute(self, query, params=()):
        if "pg_try_advisory_xact_lock" in query:
            return FakeResult((True,))
        if "SELECT last_synced_at" in query:
            return FakeResult((self.state[params[0]],) if params[0] in self.state else None)
        if query == UPSERT_BOOKING:
            self.bookings.append(params)
        elif "DELETE FROM analytics_booking_nights" in query:
            self.nights = [row for row in self.nights if row[0] != params[0]]
        elif query == UPSERT_ROOM:
            self.rooms.append(params)
        elif "INSERT INTO analytics_etl_state" in query:
            self.state[params[0]] = params[1]
        return FakeResult()

    def executemany(self, query, parameters):
        assert query == INSERT_NIGHT
        self.nights.extend(parameters)


def _booking(booking_id: ObjectId, created_at: datetime) -> dict:
    return {
        "_id": booking_id,
        "hotel": ObjectId(),
        "room": ObjectId(),
        "status": "confirmed",
        "createdAt": created_at,
        "updatedAt": created_at,
        "checkIn": datetime(2026, 12, 10),
        "checkOut": datetime(2026, 12, 12),
        "nights": 2,
        "nightlyPrices": [100.25],
        "totalPrice": 220.5,
        "cancelledAt": None,
    }


def test_incremental_query_replays_overlap_and_includes_missing_updated_at() -> None:
    last_synced = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)

    query = incremental_query(last_synced)

    assert query["$or"][0]["updatedAt"]["$gte"] == last_synced - timedelta(seconds=60)
    assert query["$or"][1] == {
        "updatedAt": None,
        "createdAt": {"$gte": last_synced - timedelta(seconds=60)},
    }


def test_incremental_source_indexes_cover_update_and_legacy_created_at_queries() -> None:
    database = mongomock.MongoClient().hotel_booking

    create_indexes(database)

    assert database.bookings.index_information()["updatedAt_1__id_1"]["key"] == [
        ("updatedAt", 1),
        ("_id", 1),
    ]
    assert database.rooms.index_information()["updatedAt_1__id_1"]["key"] == [
        ("updatedAt", 1),
        ("_id", 1),
    ]
    assert "createdAt_1" in database.bookings.index_information()
    assert "createdAt_1" in database.rooms.index_information()


def test_incremental_sync_upserts_booking_nights_and_updated_rooms() -> None:
    mongo = mongomock.MongoClient().hotel_booking
    postgres = FakePostgresConnection()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    booking_id = ObjectId()
    room_id = ObjectId()
    hotel_id = ObjectId()
    mongo.bookings.insert_one(
        {
            **_booking(booking_id, now),
            "room": room_id,
            "hotel": hotel_id,
        }
    )
    mongo.rooms.insert_one(
        {
            "_id": room_id,
            "hotel": hotel_id,
            "type": "suite",
            "isBlocked": False,
            "updatedAt": now,
        }
    )

    first = sync_analytics(mongo, postgres)

    assert first == {"skipped": False, "bookings": 1, "rooms": 1}
    assert [row[1] for row in postgres.nights] == [
        datetime(2026, 12, 10).date(),
        datetime(2026, 12, 11).date(),
    ]
    assert [float(row[2]) for row in postgres.nights] == [100.25, 110.25]

    later = now + timedelta(seconds=10)
    mongo.bookings.update_one(
        {"_id": booking_id},
        {"$set": {"status": "cancelled", "cancelledAt": later, "updatedAt": later}},
    )
    mongo.rooms.update_one(
        {"_id": room_id},
        {"$set": {"isBlocked": True, "updatedAt": later}},
    )
    old_booking = _booking(ObjectId(), now - timedelta(minutes=3))
    mongo.bookings.insert_one(old_booking)

    second = sync_analytics(mongo, postgres)

    assert second == {"skipped": False, "bookings": 1, "rooms": 1}
    assert postgres.bookings[-1][3] == "cancelled"
    assert postgres.rooms[-1][3] is True
    assert len(postgres.bookings) == 2
