from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any, Iterable

REGRESSION_FEATURES = (
    "base_price",
    "capacity",
    "star_rating",
    "lead_time_days",
    "nights",
    "adults",
    "children",
    "weekend_nights",
    "weekday_nights",
    "is_weekend_arrival",
    "is_holiday",
    "month",
    "room_type",
    "season",
    "city",
)
CANCELLATION_FEATURES = REGRESSION_FEATURES
NUMERIC_FEATURES = (
    "base_price",
    "capacity",
    "star_rating",
    "lead_time_days",
    "nights",
    "adults",
    "children",
    "weekend_nights",
    "weekday_nights",
    "is_weekend_arrival",
    "is_holiday",
    "month",
)
CATEGORICAL_FEATURES = ("room_type", "season", "city")
GUEST_CLUSTER_FEATURES = (
    "booking_count",
    "mean_adr",
    "mean_lead_time_days",
    "mean_nights",
    "cancellation_rate",
)
HOLIDAY_MONTH_DAYS = {(1, 1), (8, 15), (10, 2), (12, 25)}


def _as_date(value: date | datetime | str, field_name: str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
        except ValueError as exc:
            raise ValueError(f"{field_name} must be a valid ISO date") from exc
    raise ValueError(f"{field_name} must be a date or datetime")


def _season(month: int) -> str:
    if month in (12, 1, 2):
        return "winter"
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    return "autumn"


def build_booking_features(
    room: dict[str, Any],
    hotel: dict[str, Any],
    check_in: date | datetime | str,
    check_out: date | datetime | str,
    lead_time_days: int,
    adults: int,
    children: int,
) -> dict[str, Any]:
    arrival = _as_date(check_in, "check_in")
    departure = _as_date(check_out, "check_out")
    nights = (departure - arrival).days
    if nights < 1:
        raise ValueError("check_out must be after check_in")

    weekend_nights = sum(
        (arrival + timedelta(days=offset)).weekday() >= 5 for offset in range(nights)
    )
    location = hotel.get("location") or {}
    return {
        "base_price": float(room.get("basePrice", room.get("base_price", 0))),
        "capacity": int(room.get("capacity", 1)),
        "star_rating": float(hotel.get("starRating", hotel.get("star_rating", 3))),
        "lead_time_days": max(0, int(lead_time_days)),
        "nights": nights,
        "adults": int(adults),
        "children": int(children),
        "weekend_nights": weekend_nights,
        "weekday_nights": nights - weekend_nights,
        "is_weekend_arrival": int(arrival.weekday() >= 4),
        "is_holiday": int(
            any(
                ((arrival + timedelta(days=offset)).month,
                 (arrival + timedelta(days=offset)).day) in HOLIDAY_MONTH_DAYS
                for offset in range(nights)
            )
        ),
        "month": arrival.month,
        "room_type": str(room.get("type", room.get("room_type", "unknown"))),
        "season": _season(arrival.month),
        "city": str(location.get("city") or hotel.get("city") or "unknown"),
    }


def booking_features_from_documents(
    booking: dict[str, Any],
    room: dict[str, Any],
    hotel: dict[str, Any],
) -> dict[str, Any]:
    check_in = _as_date(booking["checkIn"], "checkIn")
    check_out = _as_date(booking["checkOut"], "checkOut")
    created_at = _as_date(booking["createdAt"], "createdAt")
    features = build_booking_features(
        room,
        hotel,
        check_in,
        check_out,
        (check_in - created_at).days,
        int(booking.get("adults", 1)),
        int(booking.get("children", 0)),
    )
    if booking.get("basePrice") is not None:
        features["base_price"] = float(booking["basePrice"])
    return features


def guest_profile_rows(bookings: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for booking in bookings:
        customer_id = booking.get("customer")
        if customer_id is None:
            continue
        grouped[str(customer_id)].append(booking)

    profiles = []
    for guest_bookings in grouped.values():
        count = len(guest_bookings)
        total_nights = 0
        total_revenue = 0.0
        lead_times = []
        cancellations = 0
        for booking in guest_bookings:
            nights = max(int(booking.get("nights", 1)), 1)
            total_nights += nights
            total_revenue += float(booking.get("totalPrice", 0))
            check_in = _as_date(booking["checkIn"], "checkIn")
            created_at = _as_date(booking["createdAt"], "createdAt")
            lead_times.append(max(0, (check_in - created_at).days))
            cancellations += booking.get("status") == "cancelled"
        profiles.append(
            {
                "booking_count": count,
                "mean_adr": total_revenue / total_nights if total_nights else 0.0,
                "mean_lead_time_days": sum(lead_times) / count,
                "mean_nights": total_nights / count,
                "cancellation_rate": cancellations / count,
            }
        )
    return profiles
