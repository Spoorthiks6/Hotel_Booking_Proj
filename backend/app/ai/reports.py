from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from psycopg import Connection
from pymongo.database import Database


def analytics_context(
    database: Database,
    connection: Connection[dict[str, Any]],
    hotel: dict[str, Any],
    start: date,
    end: date,
) -> dict[str, Any]:
    hotel_id = str(hotel["_id"])
    totals = connection.execute(
        """
        SELECT
            COALESCE(SUM(n.revenue), 0)::float AS revenue,
            COUNT(DISTINCT b.booking_id)::int AS booking_count
        FROM analytics_bookings b
        JOIN analytics_booking_nights n USING (booking_id)
        WHERE b.hotel_id = %s
          AND b.status <> 'cancelled'
          AND n.stay_date BETWEEN %s AND %s
        """,
        (hotel_id, start, end),
    ).fetchone()
    occupancy = connection.execute(
        """
        WITH calendar AS (
            SELECT generate_series(%s::date, %s::date, interval '1 day')::date AS stay_date
        ),
        rooms AS (
            SELECT room_id FROM analytics_rooms
            WHERE hotel_id = %s AND is_blocked = FALSE
        )
        SELECT
            AVG(
                CASE WHEN COUNT(DISTINCT rooms.room_id) = 0 THEN 0
                ELSE 100.0 * COUNT(DISTINCT b.room_id)
                    / COUNT(DISTINCT rooms.room_id)
                END
            )::float AS avg_occupancy
        FROM calendar
        LEFT JOIN rooms ON TRUE
        LEFT JOIN analytics_bookings b
          ON b.room_id = rooms.room_id
         AND b.status <> 'cancelled'
         AND b.check_in <= calendar.stay_date
         AND b.check_out > calendar.stay_date
        """,
        (start, end, hotel_id),
    ).fetchone()
    cancellation = connection.execute(
        """
        SELECT
            COUNT(*)::int AS total,
            COUNT(*) FILTER (WHERE status = 'cancelled')::int AS cancelled,
            COALESCE(SUM(total_price) FILTER (WHERE status = 'cancelled'), 0)::float AS lost
        FROM analytics_bookings
        WHERE hotel_id = %s
          AND created_at >= %s
          AND created_at < %s
        """,
        (
            hotel_id,
            datetime.combine(start, time.min, tzinfo=timezone.utc),
            datetime.combine(end + timedelta(days=1), time.min, tzinfo=timezone.utc),
        ),
    ).fetchone()
    daily_revenue = connection.execute(
        """
        SELECT n.stay_date AS day, SUM(n.revenue)::float AS revenue
        FROM analytics_bookings b
        JOIN analytics_booking_nights n USING (booking_id)
        WHERE b.hotel_id = %s
          AND b.status <> 'cancelled'
          AND n.stay_date BETWEEN %s AND %s
        GROUP BY n.stay_date
        ORDER BY n.stay_date
        """,
        (hotel_id, start, end),
    ).fetchall()
    return {
        "hotel": {
            "hotelId": hotel_id,
            "name": hotel["name"],
            "city": (hotel.get("location") or {}).get("city"),
        },
        "range": {"from": start.isoformat(), "to": end.isoformat()},
        "revenue": {
            "total": float(totals["revenue"]),
            "bookingCount": int(totals["booking_count"]),
        },
        "avgOccupancyPct": float(occupancy["avg_occupancy"] or 0),
        "cancellation": {
            "totalBookings": int(cancellation["total"]),
            "cancelled": int(cancellation["cancelled"]),
            "ratePct": (
                100 * int(cancellation["cancelled"]) / int(cancellation["total"])
                if cancellation["total"]
                else 0
            ),
            "lostRevenue": float(cancellation["lost"]),
        },
        "dailyRevenue": [
            {"date": row["day"].isoformat(), "revenue": float(row["revenue"])}
            for row in daily_revenue
        ],
    }
