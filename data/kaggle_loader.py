"""Small, dependency-free reader for the Kaggle Hotel Booking Demand CSV."""

import argparse
import csv
from pathlib import Path
from typing import Iterator

REQUIRED_COLUMNS = {
    "hotel",
    "is_canceled",
    "lead_time",
    "arrival_date_year",
    "arrival_date_month",
    "arrival_date_day_of_month",
    "stays_in_weekend_nights",
    "stays_in_week_nights",
    "adults",
    "children",
    "babies",
    "adr",
}


def iter_hotel_booking_demand(path: Path) -> Iterator[dict[str, str]]:
    """Yield source rows as strings after validating the Kaggle CSV header."""
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        columns = set(reader.fieldnames or ())
        missing = sorted(REQUIRED_COLUMNS - columns)
        if missing:
            raise ValueError(f"Dataset is missing required columns: {', '.join(missing)}")
        yield from reader


def validate_hotel_booking_demand(path: Path) -> dict[str, int]:
    row_count = sum(1 for _ in iter_hotel_booking_demand(path))
    return {"rows": row_count, "columns_required": len(REQUIRED_COLUMNS)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "csv_path",
        nargs="?",
        type=Path,
        default=Path("data/datasets/hotel_bookings.csv"),
    )
    args = parser.parse_args()
    report = validate_hotel_booking_demand(args.csv_path)
    print(f"Valid Kaggle Hotel Booking Demand CSV: {report}")


if __name__ == "__main__":
    main()
