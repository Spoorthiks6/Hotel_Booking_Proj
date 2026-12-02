from collections import defaultdict
from datetime import datetime, time, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from psycopg import Connection
from pymongo.database import Database

from app.database.mongo import get_database
from app.database.postgres import get_postgres_connection
from app.database.serialization import serialize
from app.services.ownership import assert_owns_hotel
from app.utils.auth import require_roles
from app.utils.dates import parse_range

router = APIRouter(prefix="/api/dashboard", tags=["analytics"])


def _authorized_hotel(database: Database, hotel_id: str, user: dict) -> dict:
    return assert_owns_hotel(database, hotel_id, user)


def _bucket(value: float, boundaries: list[int]) -> str:
    for lower, upper in zip(boundaries, boundaries[1:]):
        if lower <= value < upper:
            return f"{lower}-{upper}"
    return "other"


def _bucket_labels(boundaries: list[int]) -> list[str]:
    return [f"{lower}-{upper}" for lower, upper in zip(boundaries, boundaries[1:])]


def _utc_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _range_timestamps(start: datetime, end: datetime) -> tuple[datetime, datetime]:
    return (
        _utc_datetime(start),
        _utc_datetime(end + timedelta(days=1)),
    )


@router.get("/{hotel_id}/revenue")
def revenue_dashboard(
    hotel_id: str,
    from_date: str | None = Query(default=None, alias="from"),
    to_date: str | None = Query(default=None, alias="to"),
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
    connection: Connection[dict[str, Any]] = Depends(get_postgres_connection),
) -> dict[str, Any]:
    hotel = _authorized_hotel(database, hotel_id, user)
    start, end = parse_range(from_date, to_date)
    hotel_key = str(hotel["_id"])
    start_date, end_date = start.date(), end.date()

    totals = connection.execute(
        """
        SELECT
            COALESCE(ROUND(SUM(n.revenue), 2), 0)::float AS total_revenue,
            COUNT(DISTINCT b.booking_id)::int AS total_bookings
        FROM analytics_bookings b
        JOIN analytics_booking_nights n USING (booking_id)
        WHERE b.hotel_id = %s
          AND b.status <> 'cancelled'
          AND n.stay_date BETWEEN %s AND %s
        """,
        (hotel_key, start_date, end_date),
    ).fetchone()
    daily = connection.execute(
        """
        SELECT n.stay_date AS day, ROUND(SUM(n.revenue), 2)::float AS revenue
        FROM analytics_bookings b
        JOIN analytics_booking_nights n USING (booking_id)
        WHERE b.hotel_id = %s
          AND b.status <> 'cancelled'
          AND n.stay_date BETWEEN %s AND %s
        GROUP BY n.stay_date
        ORDER BY n.stay_date
        """,
        (hotel_key, start_date, end_date),
    ).fetchall()
    by_room_type = connection.execute(
        """
        SELECT
            COALESCE(r.room_type, 'Unknown') AS room_type,
            ROUND(SUM(n.revenue), 2)::float AS revenue
        FROM analytics_bookings b
        JOIN analytics_booking_nights n USING (booking_id)
        LEFT JOIN analytics_rooms r ON r.room_id = b.room_id
        WHERE b.hotel_id = %s
          AND b.status <> 'cancelled'
          AND n.stay_date BETWEEN %s AND %s
        GROUP BY COALESCE(r.room_type, 'Unknown')
        ORDER BY SUM(n.revenue) DESC, room_type
        """,
        (hotel_key, start_date, end_date),
    ).fetchall()

    total_revenue = float(totals["total_revenue"])
    total_bookings = int(totals["total_bookings"])
    return serialize(
        {
            "range": {"from": start, "to": end},
            "totals": {
                "totalRevenue": total_revenue,
                "totalBookings": total_bookings,
                "avgBookingValue": round(total_revenue / total_bookings, 2)
                if total_bookings
                else 0,
            },
            "revenueByDay": [
                {"_id": row["day"].isoformat(), "revenue": float(row["revenue"])}
                for row in daily
            ],
            "revenueByRoomType": [
                {"_id": row["room_type"], "revenue": float(row["revenue"])}
                for row in by_room_type
            ],
            "revenueBasis": "stay_dates",
        }
    )


@router.get("/{hotel_id}/occupancy")
def occupancy_dashboard(
    hotel_id: str,
    from_date: str | None = Query(default=None, alias="from"),
    to_date: str | None = Query(default=None, alias="to"),
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
    connection: Connection[dict[str, Any]] = Depends(get_postgres_connection),
) -> dict[str, Any]:
    hotel = _authorized_hotel(database, hotel_id, user)
    start, end = parse_range(from_date, to_date)
    rows = connection.execute(
        """
        WITH calendar AS (
            SELECT generate_series(%s::date, %s::date, interval '1 day')::date AS stay_date
        ),
        hotel_rooms AS (
            SELECT room_id
            FROM analytics_rooms
            WHERE hotel_id = %s AND is_blocked = FALSE
        )
        SELECT
            calendar.stay_date AS day,
            COUNT(DISTINCT hotel_rooms.room_id)::int AS total_rooms,
            COUNT(DISTINCT bookings.room_id)::int AS booked_rooms
        FROM calendar
        LEFT JOIN hotel_rooms ON TRUE
        LEFT JOIN analytics_bookings bookings
          ON bookings.room_id = hotel_rooms.room_id
         AND bookings.status <> 'cancelled'
         AND bookings.check_in <= calendar.stay_date
         AND bookings.check_out > calendar.stay_date
        GROUP BY calendar.stay_date
        ORDER BY calendar.stay_date
        """,
        (start.date(), end.date(), str(hotel["_id"])),
    ).fetchall()
    daily = []
    for row in rows:
        total_rooms = int(row["total_rooms"])
        booked_rooms = int(row["booked_rooms"])
        daily.append(
            {
                "date": row["day"].isoformat(),
                "occupancyPct": round(booked_rooms / total_rooms * 100, 1)
                if total_rooms
                else 0,
                "totalRooms": total_rooms,
                "bookedRooms": booked_rooms,
            }
        )
    average = sum(day["occupancyPct"] for day in daily) / len(daily) if daily else 0
    return serialize(
        {
            "range": {"from": start, "to": end},
            "avgOccupancy": round(average, 1),
            "daily": daily,
        }
    )


@router.get("/{hotel_id}/booking-trends")
def booking_trends(
    hotel_id: str,
    from_date: str | None = Query(default=None, alias="from"),
    to_date: str | None = Query(default=None, alias="to"),
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
    connection: Connection[dict[str, Any]] = Depends(get_postgres_connection),
) -> dict[str, Any]:
    hotel = _authorized_hotel(database, hotel_id, user)
    start, end = parse_range(from_date, to_date)
    start_at, end_exclusive = _range_timestamps(start, end)
    bookings = connection.execute(
        """
        SELECT created_at, check_in, status, nights
        FROM analytics_bookings
        WHERE hotel_id = %s AND created_at >= %s AND created_at < %s
        ORDER BY created_at, booking_id
        """,
        (str(hotel["_id"]), start_at, end_exclusive),
    ).fetchall()

    grouped: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"totalBookings": 0, "confirmed": 0, "cancelled": 0, "nights": 0}
    )
    boundaries = [0, 1, 3, 7, 14, 30, 90, 100000]
    lead_buckets: dict[str, int] = defaultdict(int)
    for booking in bookings:
        created_at = _utc_datetime(booking["created_at"])
        day = created_at.date().isoformat()
        item = grouped[day]
        item["totalBookings"] += 1
        if booking["status"] == "confirmed":
            item["confirmed"] += 1
        if booking["status"] == "cancelled":
            item["cancelled"] += 1
        item["nights"] += int(booking["nights"])
        check_in = datetime.combine(booking["check_in"], time.min, tzinfo=timezone.utc)
        lead_days = max(0, (check_in - created_at).days)
        lead_buckets[_bucket(lead_days, boundaries)] += 1

    trends = [
        {
            "_id": day,
            "totalBookings": values["totalBookings"],
            "confirmed": values["confirmed"],
            "cancelled": values["cancelled"],
            "avgNights": values["nights"] / values["totalBookings"],
        }
        for day, values in sorted(grouped.items())
    ]
    return serialize(
        {
            "range": {"from": start, "to": end},
            "trends": trends,
            "bookingLeadTimeBuckets": [
                {"_id": bucket, "count": lead_buckets[bucket]}
                for bucket in _bucket_labels(boundaries)
                if bucket in lead_buckets
            ],
        }
    )


@router.get("/{hotel_id}/cancellations")
def cancellation_analysis(
    hotel_id: str,
    from_date: str | None = Query(default=None, alias="from"),
    to_date: str | None = Query(default=None, alias="to"),
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
    connection: Connection[dict[str, Any]] = Depends(get_postgres_connection),
) -> dict[str, Any]:
    hotel = _authorized_hotel(database, hotel_id, user)
    start, end = parse_range(from_date, to_date)
    start_at, end_exclusive = _range_timestamps(start, end)
    hotel_key = str(hotel["_id"])
    totals = connection.execute(
        """
        SELECT
            COUNT(*)::int AS total_bookings,
            COUNT(*) FILTER (WHERE status = 'cancelled')::int AS total_cancellations,
            COALESCE(
                SUM(total_price) FILTER (WHERE status = 'cancelled'),
                0
            )::float AS lost_revenue
        FROM analytics_bookings
        WHERE hotel_id = %s AND created_at >= %s AND created_at < %s
        """,
        (hotel_key, start_at, end_exclusive),
    ).fetchone()
    cancellations = connection.execute(
        """
        SELECT cancelled_at, check_in
        FROM analytics_bookings
        WHERE hotel_id = %s
          AND status = 'cancelled'
          AND cancelled_at >= %s
          AND cancelled_at < %s
        ORDER BY cancelled_at, booking_id
        """,
        (hotel_key, start_at, end_exclusive),
    ).fetchall()

    boundaries = [-100000, 0, 1, 3, 7, 14, 100000]
    by_day: dict[str, int] = defaultdict(int)
    lead_buckets: dict[str, int] = defaultdict(int)
    for booking in cancellations:
        cancelled_at = _utc_datetime(booking["cancelled_at"])
        by_day[cancelled_at.date().isoformat()] += 1
        check_in = datetime.combine(booking["check_in"], time.min, tzinfo=timezone.utc)
        lead_days = (check_in - cancelled_at).total_seconds() / 86400
        lead_buckets[_bucket(lead_days, boundaries)] += 1

    return serialize(
        {
            "range": {"from": start, "to": end},
            "totalBookings": int(totals["total_bookings"]),
            "totalCancellations": int(totals["total_cancellations"]),
            "cancellationRate": round(
                int(totals["total_cancellations"]) / int(totals["total_bookings"]) * 100,
                1,
            )
            if totals["total_bookings"]
            else 0,
            "lostRevenue": float(totals["lost_revenue"]),
            "cancellationsByDay": [
                {"_id": day, "cancellations": amount} for day, amount in sorted(by_day.items())
            ],
            "leadTimeAtCancellation": [
                {"_id": bucket, "count": lead_buckets[bucket]}
                for bucket in _bucket_labels(boundaries)
                if bucket in lead_buckets
            ],
        }
    )
