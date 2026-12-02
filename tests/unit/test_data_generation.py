import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

from data.generate_synthetic import generate_synthetic_data
from data.kaggle_loader import iter_hotel_booking_demand, validate_hotel_booking_demand


class SyntheticDataTests(unittest.TestCase):
    def test_generates_expected_files_and_non_overlapping_active_stays(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory)
            counts = generate_synthetic_data(
                output_dir,
                booking_count=120,
                seed=9,
                as_of=date(2026, 1, 1),
            )

            self.assertEqual(counts["bookings"], 120)
            self.assertEqual(counts["hotels"], 20)
            self.assertTrue((output_dir / "hotels.csv").is_file())
            self.assertTrue((output_dir / "rooms.csv").is_file())
            self.assertTrue((output_dir / "users.csv").is_file())
            self.assertTrue((output_dir / "reviews.csv").is_file())

            with (output_dir / "bookings.csv").open(newline="", encoding="utf-8") as source:
                bookings = list(csv.DictReader(source))

            occupied_nights: set[tuple[str, date]] = set()
            for booking in bookings:
                if booking["status"] == "cancelled":
                    continue
                first_night = date.fromisoformat(booking["check_in"][:10])
                for offset in range(int(booking["nights"])):
                    key = (booking["room_id"], date.fromordinal(first_night.toordinal() + offset))
                    self.assertNotIn(key, occupied_nights)
                    occupied_nights.add(key)

    def test_kaggle_loader_validates_and_streams_csv_rows(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "hotel_bookings.csv"
            columns = (
                "hotel,is_canceled,lead_time,arrival_date_year,arrival_date_month,"
                "arrival_date_day_of_month,stays_in_weekend_nights,stays_in_week_nights,"
                "adults,children,babies,adr"
            )
            path.write_text(
                f"{columns}\nCity Hotel,0,10,2018,July,1,1,2,2,0,0,120\n",
                encoding="utf-8",
            )

            self.assertEqual(validate_hotel_booking_demand(path)["rows"], 1)
            rows = list(iter_hotel_booking_demand(path))
            self.assertEqual(rows[0]["hotel"], "City Hotel")
            self.assertEqual(rows[0]["adr"], "120")

    def test_kaggle_loader_reports_missing_required_columns(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "incomplete.csv"
            path.write_text("hotel,is_canceled\nCity Hotel,0\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "missing required columns"):
                list(iter_hotel_booking_demand(path))


if __name__ == "__main__":
    unittest.main()
