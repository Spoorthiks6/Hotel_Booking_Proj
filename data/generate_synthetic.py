#!/usr/bin/env python3
"""Generate deterministic, clearly synthetic hotel-booking CSV datasets."""

import argparse
import csv
import random
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Iterable

HOTEL_COUNT = 20
ROOMS_PER_HOTEL = 10
CUSTOMER_COUNT = 1200
CITY_NAMES = (
    ("Bengaluru", "Karnataka"),
    ("Mumbai", "Maharashtra"),
    ("Jaipur", "Rajasthan"),
    ("Kochi", "Kerala"),
    ("Hyderabad", "Telangana"),
    ("Pune", "Maharashtra"),
    ("Goa", "Goa"),
    ("Chennai", "Tamil Nadu"),
)
ROOM_TYPES = ("single", "double", "deluxe", "suite")
HOLIDAY_MONTH_DAYS = {(1, 1), (8, 15), (10, 2), (12, 25)}
REVIEW_TEXTS = (
    "Synthetic review: a pleasant stay and helpful service.",
    "Synthetic review: comfortable room and convenient location.",
    "Synthetic review: good value and an enjoyable visit.",
    "Synthetic review: the stay met expectations.",
)

HOTEL_FIELDS = (
    "hotel_id",
    "name",
    "city",
    "state",
    "country",
    "currency",
    "star_rating",
    "created_at",
)
ROOM_FIELDS = (
    "room_id",
    "hotel_id",
    "room_number",
    "room_type",
    "capacity",
    "base_price",
    "is_blocked",
)
USER_FIELDS = ("user_id", "name", "email", "role", "created_at")
BOOKING_FIELDS = (
    "booking_id",
    "user_id",
    "hotel_id",
    "room_id",
    "check_in",
    "check_out",
    "nights",
    "booking_created_at",
    "lead_time_days",
    "adults",
    "children",
    "guests",
    "weekend_nights",
    "weekday_nights",
    "is_weekend_arrival",
    "is_holiday",
    "season",
    "adr",
    "total_price",
    "status",
    "cancelled_at",
)
REVIEW_FIELDS = (
    "review_id",
    "booking_id",
    "user_id",
    "hotel_id",
    "rating",
    "text",
    "created_at",
)


def _utc_iso(day: date, hour: int = 0) -> str:
    return datetime.combine(day, time(hour=hour), tzinfo=timezone.utc).isoformat()


def _season(month: int) -> str:
    if month in (12, 1, 2):
        return "winter"
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    return "autumn"


def _date_range(start: date, end: date) -> list[date]:
    days = (end - start).days
    return [start + timedelta(days=offset) for offset in range(days + 1)]


def _write_csv(path: Path, fields: Iterable[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _reference_rows(rng: random.Random, created_at: date) -> tuple[list[dict], ...]:
    hotels = []
    rooms = []
    users = []

    for index in range(1, HOTEL_COUNT + 1):
        city, state = CITY_NAMES[(index - 1) % len(CITY_NAMES)]
        hotel_id = f"hotel_{index:04d}"
        hotels.append(
            {
                "hotel_id": hotel_id,
                "name": f"Synthetic {city} Hotel {index:02d}",
                "city": city,
                "state": state,
                "country": "India",
                "currency": "INR",
                "star_rating": rng.choices((2, 3, 4, 5), weights=(1, 4, 4, 1))[0],
                "created_at": _utc_iso(created_at),
            }
        )
        staff_id = f"user_staff_{index:04d}"
        users.append(
            {
                "user_id": staff_id,
                "name": f"Synthetic Staff {index:04d}",
                "email": f"staff{index:04d}@example.invalid",
                "role": "staff",
                "created_at": _utc_iso(created_at),
            }
        )
        for room_index in range(1, ROOMS_PER_HOTEL + 1):
            room_id = f"room_{index:04d}_{room_index:03d}"
            room_type = ROOM_TYPES[(room_index - 1) % len(ROOM_TYPES)]
            base_price = rng.randrange(1800, 15001, 100)
            rooms.append(
                {
                    "room_id": room_id,
                    "hotel_id": hotel_id,
                    "room_number": f"{100 + room_index}",
                    "room_type": room_type,
                    "capacity": {"single": 1, "double": 2, "deluxe": 3, "suite": 4}[
                        room_type
                    ],
                    "base_price": base_price,
                    "is_blocked": False,
                }
            )

    for index in range(1, CUSTOMER_COUNT + 1):
        users.append(
            {
                "user_id": f"user_customer_{index:05d}",
                "name": f"Synthetic Guest {index:05d}",
                "email": f"guest{index:05d}@example.invalid",
                "role": "customer",
                "created_at": _utc_iso(created_at - timedelta(days=rng.randint(0, 1500))),
            }
        )

    users.append(
        {
            "user_id": "user_admin_0001",
            "name": "Synthetic Administrator",
            "email": "admin@example.invalid",
            "role": "admin",
            "created_at": _utc_iso(created_at),
        }
    )
    return hotels, rooms, users


def generate_synthetic_data(
    output_dir: Path,
    booking_count: int = 5000,
    seed: int = 42,
    as_of: date | None = None,
) -> dict[str, int]:
    if booking_count < 1:
        raise ValueError("booking_count must be at least 1")

    rng = random.Random(seed)
    today = as_of or date.today()
    first_day = date(today.year - 3, 1, 1)
    last_day = date(today.year + 1, 12, 31)
    candidates = _date_range(first_day, last_day)
    date_weights = [
        (1.25 if day.weekday() >= 4 else 1.0)
        * (1.6 if (day.month, day.day) in HOLIDAY_MONTH_DAYS else 1.0)
        * (1.25 if day.month in (6, 7, 8, 12) else 1.0)
        for day in candidates
    ]

    hotels, rooms, users = _reference_rows(rng, today)
    customers = [user for user in users if user["role"] == "customer"]
    rooms_by_hotel: dict[str, list[dict]] = defaultdict(list)
    room_nights: dict[str, set[date]] = defaultdict(set)
    for room in rooms:
        rooms_by_hotel[room["hotel_id"]].append(room)
    hotel_ids = [hotel["hotel_id"] for hotel in hotels]

    bookings = []
    max_attempts = booking_count * 100
    attempts = 0
    while len(bookings) < booking_count and attempts < max_attempts:
        attempts += 1
        check_in = rng.choices(candidates, weights=date_weights, k=1)[0]
        nights = rng.randint(1, 7)
        check_out = check_in + timedelta(days=nights)
        if check_out > last_day:
            continue

        hotel_id = rng.choice(hotel_ids)
        room = rng.choice(rooms_by_hotel[hotel_id])
        stay_nights = [check_in + timedelta(days=offset) for offset in range(nights)]
        if any(night in room_nights[room["room_id"]] for night in stay_nights):
            continue

        lead_time = min(int(rng.triangular(0, 240, 24)), (check_in - first_day).days)
        booking_created = check_in - timedelta(days=lead_time)
        holiday = any((night.month, night.day) in HOLIDAY_MONTH_DAYS for night in stay_nights)
        weekend_nights = sum(night.weekday() >= 5 for night in stay_nights)
        weekday_nights = nights - weekend_nights
        adults = rng.choices((1, 2, 3, 4), weights=(2, 6, 2, 1))[0]
        children = rng.choices((0, 1, 2), weights=(8, 2, 1))[0]
        season = _season(check_in.month)

        cancellation_probability = min(0.42, 0.08 + lead_time / 700 + (0.05 if holiday else 0))
        cancelled = lead_time > 0 and rng.random() < cancellation_probability
        status = (
            "cancelled"
            if cancelled
            else "completed"
            if check_out <= today
            else "confirmed"
        )

        base_price = int(room["base_price"])
        seasonal_multiplier = 1.18 if season in ("summer", "winter") else 1.0
        nightly_rates = [
            round(
                base_price
                * seasonal_multiplier
                * (1.12 if night.weekday() >= 5 else 1.0)
                * (1.2 if (night.month, night.day) in HOLIDAY_MONTH_DAYS else 1.0),
            2)
            for night in stay_nights
        ]
        total_price = round(sum(nightly_rates), 2)
        booking_id = f"booking_{len(bookings) + 1:07d}"

        cancelled_at = ""
        if cancelled:
            days_after_creation = rng.randint(0, max(0, lead_time - 1))
            cancelled_at = _utc_iso(booking_created + timedelta(days=days_after_creation), 12)
        else:
            for night in stay_nights:
                room_nights[room["room_id"]].add(night)

        bookings.append(
            {
                "booking_id": booking_id,
                "user_id": rng.choice(customers)["user_id"],
                "hotel_id": hotel_id,
                "room_id": room["room_id"],
                "check_in": _utc_iso(check_in),
                "check_out": _utc_iso(check_out),
                "nights": nights,
                "booking_created_at": _utc_iso(booking_created),
                "lead_time_days": lead_time,
                "adults": adults,
                "children": children,
                "guests": adults + children,
                "weekend_nights": weekend_nights,
                "weekday_nights": weekday_nights,
                "is_weekend_arrival": check_in.weekday() >= 4,
                "is_holiday": holiday,
                "season": season,
                "adr": round(total_price / nights, 2),
                "total_price": total_price,
                "status": status,
                "cancelled_at": cancelled_at,
            }
        )

    if len(bookings) != booking_count:
        raise RuntimeError(
            f"Generated {len(bookings)} of {booking_count} requested bookings "
            f"after {attempts} attempts; reduce the count or widen the date range."
        )

    completed_bookings = [
        booking for booking in bookings if booking["status"] == "completed"
    ]
    reviews = []
    for booking in completed_bookings:
        if rng.random() >= 0.24:
            continue
        check_out = date.fromisoformat(str(booking["check_out"])[:10])
        review_latest_day = min(today, check_out + timedelta(days=30))
        reviews.append(
            {
                "review_id": f"review_{len(reviews) + 1:07d}",
                "booking_id": booking["booking_id"],
                "user_id": booking["user_id"],
                "hotel_id": booking["hotel_id"],
                "rating": rng.choices((1, 2, 3, 4, 5), weights=(1, 2, 5, 15, 17))[0],
                "text": rng.choice(REVIEW_TEXTS),
                "created_at": _utc_iso(
                    check_out + timedelta(days=rng.randint(0, (review_latest_day - check_out).days)),
                    12,
                ),
            }
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(output_dir / "hotels.csv", HOTEL_FIELDS, hotels)
    _write_csv(output_dir / "rooms.csv", ROOM_FIELDS, rooms)
    _write_csv(output_dir / "users.csv", USER_FIELDS, users)
    _write_csv(output_dir / "bookings.csv", BOOKING_FIELDS, bookings)
    _write_csv(output_dir / "reviews.csv", REVIEW_FIELDS, reviews)

    return {
        "hotels": len(hotels),
        "rooms": len(rooms),
        "users": len(users),
        "bookings": len(bookings),
        "reviews": len(reviews),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/generated"))
    parser.add_argument("--bookings", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        default=date.today(),
        help="Reference date in YYYY-MM-DD format (default: today)",
    )
    args = parser.parse_args()
    counts = generate_synthetic_data(args.output_dir, args.bookings, args.seed, args.as_of)
    print(f"Synthetic data written to {args.output_dir}: {counts}")


if __name__ == "__main__":
    main()
