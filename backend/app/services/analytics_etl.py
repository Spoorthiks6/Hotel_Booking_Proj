from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from psycopg import Connection
from pymongo.database import Database

SYNC_OVERLAP = timedelta(seconds=60)
ADVISORY_LOCK_KEY = 731904221

SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS analytics_bookings (
        booking_id TEXT PRIMARY KEY,
        hotel_id TEXT NOT NULL,
        room_id TEXT NOT NULL,
        status TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL,
        check_in DATE NOT NULL,
        check_out DATE NOT NULL,
        nights INTEGER NOT NULL,
        total_price NUMERIC(18, 2) NOT NULL,
        cancelled_at TIMESTAMPTZ
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS analytics_booking_nights (
        booking_id TEXT NOT NULL REFERENCES analytics_bookings(booking_id) ON DELETE CASCADE,
        stay_date DATE NOT NULL,
        revenue NUMERIC(18, 6) NOT NULL,
        PRIMARY KEY (booking_id, stay_date)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS analytics_rooms (
        room_id TEXT PRIMARY KEY,
        hotel_id TEXT NOT NULL,
        room_type TEXT NOT NULL,
        is_blocked BOOLEAN NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS analytics_etl_state (
        source_collection TEXT PRIMARY KEY,
        last_synced_at TIMESTAMPTZ NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS analytics_bookings_hotel_created_idx ON analytics_bookings (hotel_id, created_at)",
    "CREATE INDEX IF NOT EXISTS analytics_bookings_room_dates_idx ON analytics_bookings (room_id, check_in, check_out)",
    "CREATE INDEX IF NOT EXISTS analytics_booking_nights_date_idx ON analytics_booking_nights (stay_date, booking_id)",
    "CREATE INDEX IF NOT EXISTS analytics_rooms_hotel_idx ON analytics_rooms (hotel_id, is_blocked)",
)

UPSERT_BOOKING = """
INSERT INTO analytics_bookings (
    booking_id, hotel_id, room_id, status, created_at,
    check_in, check_out, nights, total_price, cancelled_at
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (booking_id) DO UPDATE SET
    hotel_id = EXCLUDED.hotel_id,
    room_id = EXCLUDED.room_id,
    status = EXCLUDED.status,
    created_at = EXCLUDED.created_at,
    check_in = EXCLUDED.check_in,
    check_out = EXCLUDED.check_out,
    nights = EXCLUDED.nights,
    total_price = EXCLUDED.total_price,
    cancelled_at = EXCLUDED.cancelled_at
"""

UPSERT_ROOM = """
INSERT INTO analytics_rooms (room_id, hotel_id, room_type, is_blocked)
VALUES (%s, %s, %s, %s)
ON CONFLICT (room_id) DO UPDATE SET
    hotel_id = EXCLUDED.hotel_id,
    room_type = EXCLUDED.room_type,
    is_blocked = EXCLUDED.is_blocked
"""

INSERT_NIGHT = """
INSERT INTO analytics_booking_nights (booking_id, stay_date, revenue)
VALUES (%s, %s, %s)
ON CONFLICT (booking_id, stay_date) DO UPDATE
SET revenue = EXCLUDED.revenue
"""


def initialize_analytics_schema(connection: Connection[Any]) -> None:
    for statement in SCHEMA_STATEMENTS:
        connection.execute(statement)
    connection.commit()


def incremental_query(last_synced_at: datetime | None) -> dict[str, Any]:
    if last_synced_at is None:
        return {}
    overlap_start = last_synced_at - SYNC_OVERLAP
    return {
        "$or": [
            {"updatedAt": {"$gte": overlap_start}},
            {"updatedAt": None, "createdAt": {"$gte": overlap_start}},
        ]
    }


def _as_utc(value: datetime, field_name: str) -> datetime:
    if not isinstance(value, datetime):
        raise ValueError(f"Analytics source field {field_name} must be a datetime")
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _decimal(value: Any) -> Decimal:
    return Decimal(str(value))


def _booking_values(booking: dict[str, Any]) -> tuple[tuple[Any, ...], list[tuple[Any, ...]]]:
    check_in = booking.get("checkIn")
    check_out = booking.get("checkOut")
    if not isinstance(check_in, datetime) or not isinstance(check_out, datetime):
        raise ValueError(f"Booking {booking.get('_id')} has invalid stay dates")
    check_in_date = _as_utc(check_in, "checkIn").date()
    check_out_date = _as_utc(check_out, "checkOut").date()
    days = (check_out_date - check_in_date).days
    if days <= 0:
        raise ValueError(f"Booking {booking.get('_id')} must contain at least one stay night")

    booking_id = str(booking["_id"])
    total_price = _decimal(booking["totalPrice"])
    nightly_prices = booking.get("nightlyPrices") or []
    fallback_price = total_price / Decimal(days)
    night_rows = []
    for offset in range(days):
        value = nightly_prices[offset] if offset < len(nightly_prices) else fallback_price
        night_rows.append(
            (
                booking_id,
                check_in_date + timedelta(days=offset),
                _decimal(value),
            )
        )

    values = (
        booking_id,
        str(booking["hotel"]),
        str(booking["room"]),
        booking["status"],
        _as_utc(booking["createdAt"], "createdAt"),
        check_in_date,
        check_out_date,
        int(booking.get("nights", days)),
        total_price,
        _as_utc(booking["cancelledAt"], "cancelledAt")
        if booking.get("cancelledAt") is not None
        else None,
    )
    return values, night_rows


def _room_values(room: dict[str, Any]) -> tuple[Any, ...]:
    return (
        str(room["_id"]),
        str(room["hotel"]),
        str(room.get("type") or "Unknown"),
        bool(room.get("isBlocked", False)),
    )


def _last_synced_at(connection: Connection[Any], source: str) -> datetime | None:
    row = connection.execute(
        "SELECT last_synced_at FROM analytics_etl_state WHERE source_collection = %s",
        (source,),
    ).fetchone()
    return row[0] if row else None


def _save_sync_state(
    connection: Connection[Any],
    source: str,
    synced_at: datetime,
) -> None:
    connection.execute(
        """
        INSERT INTO analytics_etl_state (source_collection, last_synced_at)
        VALUES (%s, %s)
        ON CONFLICT (source_collection) DO UPDATE
        SET last_synced_at = EXCLUDED.last_synced_at
        """,
        (source, synced_at),
    )


def sync_analytics(mongo: Database, connection: Connection[Any]) -> dict[str, int | bool]:
    synced_at = datetime.now(timezone.utc)
    with connection.transaction():
        lock = connection.execute(
            "SELECT pg_try_advisory_xact_lock(%s)",
            (ADVISORY_LOCK_KEY,),
        ).fetchone()
        if not lock or not lock[0]:
            return {"skipped": True, "bookings": 0, "rooms": 0}

        booking_query = incremental_query(_last_synced_at(connection, "bookings"))
        room_query = incremental_query(_last_synced_at(connection, "rooms"))
        bookings = mongo.bookings.find(booking_query).sort(
            [("updatedAt", 1), ("_id", 1)]
        )
        booking_count = 0
        for booking in bookings:
            values, night_rows = _booking_values(booking)
            connection.execute(UPSERT_BOOKING, values)
            connection.execute(
                "DELETE FROM analytics_booking_nights WHERE booking_id = %s",
                (values[0],),
            )
            if night_rows:
                connection.executemany(INSERT_NIGHT, night_rows)
            booking_count += 1

        rooms = mongo.rooms.find(room_query).sort([("updatedAt", 1), ("_id", 1)])
        room_count = 0
        for room in rooms:
            connection.execute(UPSERT_ROOM, _room_values(room))
            room_count += 1

        _save_sync_state(connection, "bookings", synced_at)
        _save_sync_state(connection, "rooms", synced_at)
    return {"skipped": False, "bookings": booking_count, "rooms": room_count}
