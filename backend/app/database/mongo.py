from fastapi import Request
from pymongo.database import Database


def get_database(request: Request) -> Database:
    return request.app.state.database


def create_indexes(database: Database) -> None:
    database.users.create_index("email", unique=True)
    database.users.create_index("googleId", unique=True, sparse=True)
    database.hotels.create_index("location.city")
    database.rooms.create_index([("hotel", 1), ("roomNumber", 1)], unique=True)
    database.rooms.create_index([("updatedAt", 1), ("_id", 1)])
    database.rooms.create_index("createdAt")
    database.bookings.create_index([("room", 1), ("status", 1), ("checkIn", 1), ("checkOut", 1)])
    database.bookings.create_index([("hotel", 1), ("createdAt", -1)])
    database.bookings.create_index([("customer", 1), ("createdAt", -1)])
    database.bookings.create_index([("updatedAt", 1), ("_id", 1)])
    database.bookings.create_index("createdAt")
    # Keep Mongoose's original collection name so existing booking locks remain authoritative.
    locks = database["roomdatelocks"]
    expected_lock_key = [("room", 1), ("date", 1)]
    lock_indexes = [
        index
        for index in locks.index_information().values()
        if index.get("key") == expected_lock_key
    ]
    if lock_indexes and not any(index.get("unique") is True for index in lock_indexes):
        raise RuntimeError(
            "Existing room/date lock index is not unique; refusing to weaken booking safety"
        )
    if not lock_indexes:
        locks.create_index(expected_lock_key, unique=True)
    locks.create_index("booking")
    database.reviews.create_index("booking", unique=True)
    database.reviews.create_index([("hotel", 1), ("createdAt", -1)])
    database.ai_reports.create_index([("hotel", 1), ("createdAt", -1)])
    database["priceoverrides"].create_index(
        [("hotel", 1), ("startDate", 1), ("endDate", 1)]
    )
