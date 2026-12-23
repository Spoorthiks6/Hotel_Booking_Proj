from datetime import date, datetime, timedelta, timezone

from bson import ObjectId
from fastapi.testclient import TestClient

from app.database.postgres import get_postgres_connection
from tests.conftest import assign_hotel_access, register


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


class FakeAnalyticsConnection:
    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def execute(self, query, params):
        self.calls.append((query, params))
        return FakeResult(self.results.pop(0))


def _create_staff_hotel(client, database, email):
    staff, token = register(client, email, role="staff")
    hotel_id = ObjectId()
    database.hotels.insert_one(
        {
            "_id": hotel_id,
            "name": "Analytics Hotel",
            "owner": ObjectId(staff["id"]),
            "location": {"city": "Test", "country": "Test"},
        }
    )
    assign_hotel_access(database, ObjectId(staff["id"]), hotel_id)
    return hotel_id, token


def test_revenue_dashboard_uses_inclusive_from_to_query_and_checks_owner(api) -> None:
    client, database = api
    staff, token = register(client, "analytics-staff@example.com", role="staff")
    hotel_id = ObjectId()
    room_id = ObjectId()
    check_in = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None) + timedelta(days=4)
    check_out = check_in + timedelta(days=2)
    database.hotels.insert_one(
        {
            "_id": hotel_id,
            "name": "Analytics Hotel",
            "owner": ObjectId(staff["id"]),
            "location": {"city": "Test", "country": "Test"},
        }
    )
    assign_hotel_access(database, ObjectId(staff["id"]), hotel_id)
    database.rooms.insert_one(
        {
            "_id": room_id,
            "hotel": hotel_id,
            "roomNumber": "501",
            "type": "double",
            "basePrice": 150,
            "capacity": 2,
            "isBlocked": False,
        }
    )
    customer_id = database.users.insert_one(
        {
            "name": "Analytics Guest",
            "email": "analytics-guest@example.com",
            "role": "customer",
        }
    ).inserted_id
    database.bookings.insert_one(
        {
            "room": room_id,
            "hotel": hotel_id,
            "customer": customer_id,
            "checkIn": check_in,
            "checkOut": check_out,
            "nights": 2,
            "nightlyPrices": [150, 175],
            "totalPrice": 325,
            "status": "confirmed",
            "createdAt": check_in - timedelta(days=3),
        }
    )
    analytics_connection = FakeAnalyticsConnection(
        [
            [{"total_revenue": 325.0, "total_bookings": 1}],
            [
                {"day": check_in.date(), "revenue": 150.0},
                {"day": (check_in + timedelta(days=1)).date(), "revenue": 175.0},
            ],
            [{"room_type": "double", "revenue": 325.0}],
        ]
    )
    client.app.dependency_overrides[get_postgres_connection] = lambda: analytics_connection

    url = f"/api/dashboard/{hotel_id}/revenue?from={check_in.date().isoformat()}&to={(check_in + timedelta(days=1)).date().isoformat()}"
    response = client.get(url, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["range"]["from"] == f"{check_in.date().isoformat()}T00:00:00Z"
    assert body["range"]["to"] == f"{(check_in + timedelta(days=1)).date().isoformat()}T00:00:00Z"
    assert body["totals"]["totalRevenue"] == 325
    assert body["totals"]["totalBookings"] == 1
    assert [row["revenue"] for row in body["revenueByDay"]] == [150, 175]
    assert body["revenueByRoomType"] == [{"_id": "double", "revenue": 325.0}]
    assert analytics_connection.calls[0][1] == (
        str(hotel_id),
        check_in.date(),
        (check_in + timedelta(days=1)).date(),
    )

    other_staff, other_token = register(client, "other-analytics-staff@example.com", role="staff")
    assert other_staff["id"] != staff["id"]
    forbidden = client.get(
        f"/api/dashboard/{hotel_id}/occupancy",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert forbidden.status_code == 403


def test_occupancy_dashboard_calculates_daily_and_average_percentages(api) -> None:
    client, database = api
    hotel_id, token = _create_staff_hotel(client, database, "occupancy-staff@example.com")
    connection = FakeAnalyticsConnection(
        [
            [
                {"day": date(2026, 12, 1), "total_rooms": 2, "booked_rooms": 1},
                {"day": date(2026, 12, 2), "total_rooms": 0, "booked_rooms": 0},
            ]
        ]
    )
    client.app.dependency_overrides[get_postgres_connection] = lambda: connection

    response = client.get(
        f"/api/dashboard/{hotel_id}/occupancy?from=2026-12-01&to=2026-12-02",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["avgOccupancy"] == 25
    assert response.json()["daily"] == [
        {"date": "2026-12-01", "occupancyPct": 50.0, "totalRooms": 2, "bookedRooms": 1},
        {"date": "2026-12-02", "occupancyPct": 0, "totalRooms": 0, "bookedRooms": 0},
    ]


def test_booking_trends_preserves_status_counts_and_lead_time_buckets(api) -> None:
    client, database = api
    hotel_id, token = _create_staff_hotel(client, database, "trends-staff@example.com")
    created_at = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
    connection = FakeAnalyticsConnection(
        [
            [
                {
                    "created_at": created_at,
                    "check_in": date(2026, 12, 4),
                    "status": "confirmed",
                    "nights": 2,
                },
                {
                    "created_at": created_at + timedelta(hours=1),
                    "check_in": date(2026, 12, 4),
                    "status": "cancelled",
                    "nights": 3,
                },
            ]
        ]
    )
    client.app.dependency_overrides[get_postgres_connection] = lambda: connection

    response = client.get(
        f"/api/dashboard/{hotel_id}/booking-trends?from=2026-12-01&to=2026-12-01",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["trends"] == [
        {
            "_id": "2026-12-01",
            "totalBookings": 2,
            "confirmed": 1,
            "cancelled": 1,
            "avgNights": 2.5,
        }
    ]
    assert response.json()["bookingLeadTimeBuckets"] == [{"_id": "1-3", "count": 2}]


def test_cancellation_dashboard_calculates_rate_and_cancellation_lead_time(api) -> None:
    client, database = api
    hotel_id, token = _create_staff_hotel(client, database, "cancellations-staff@example.com")
    connection = FakeAnalyticsConnection(
        [
            [{"total_bookings": 4, "total_cancellations": 1, "lost_revenue": 125.0}],
            [
                {
                    "cancelled_at": datetime(2026, 12, 3, 12, tzinfo=timezone.utc),
                    "check_in": date(2026, 12, 5),
                }
            ],
        ]
    )
    client.app.dependency_overrides[get_postgres_connection] = lambda: connection

    response = client.get(
        f"/api/dashboard/{hotel_id}/cancellations?from=2026-12-01&to=2026-12-05",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["totalBookings"] == 4
    assert body["totalCancellations"] == 1
    assert body["cancellationRate"] == 25
    assert body["lostRevenue"] == 125
    assert body["cancellationsByDay"] == [{"_id": "2026-12-03", "cancellations": 1}]
    assert body["leadTimeAtCancellation"] == [{"_id": "1-3", "count": 1}]
