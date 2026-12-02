import logging
from pathlib import Path

import pytest

pyspark = pytest.importorskip("pyspark")
from pyspark.sql import SparkSession

from data.spark_etl import monthly_metrics


@pytest.fixture(scope="module")
def spark():
    logging.getLogger("py4j.clientserver").setLevel(logging.WARNING)
    session = (
        SparkSession.builder.master("local[1]")
        .appName("hotel-booking-spark-etl-test")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    yield session
    session.stop()


def write_csv(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


def test_monthly_metrics_excludes_cancelled_revenue_and_guest_fields(spark, tmp_path):
    source = write_csv(
        tmp_path / "bookings.csv",
        "booking_id,hotel_id,check_in,total_price,status,user_email\n"
        "b1,h1,2026-12-01T00:00:00+00:00,1200,completed,guest@example.invalid\n"
        "b2,h1,2026-12-15T00:00:00+00:00,900,cancelled,other@example.invalid\n"
        "b3,h1,2027-01-03T00:00:00+00:00,700,confirmed,third@example.invalid\n",
    )

    rows = {
        (row.hotel_id, row.month): row.asDict()
        for row in monthly_metrics(spark, source).collect()
    }

    assert rows[("h1", "2026-12")]["booking_count"] == 2
    assert rows[("h1", "2026-12")]["cancelled_count"] == 1
    assert rows[("h1", "2026-12")]["non_cancelled_revenue_inr"] == 1200
    assert rows[("h1", "2027-01")]["non_cancelled_revenue_inr"] == 700
    assert "user_email" not in rows[("h1", "2026-12")]


def test_monthly_metrics_rejects_invalid_rows(spark, tmp_path):
    source = write_csv(
        tmp_path / "invalid.csv",
        "booking_id,hotel_id,check_in,total_price,status\n"
        "b1,h1,not-a-date,1200,completed\n",
    )

    with pytest.raises(ValueError, match="1 invalid row"):
        monthly_metrics(spark, source)


def test_monthly_metrics_rejects_duplicate_booking_ids(spark, tmp_path):
    source = write_csv(
        tmp_path / "duplicates.csv",
        "booking_id,hotel_id,check_in,total_price,status\n"
        "b1,h1,2026-12-01,1200,completed\n"
        "b1,h2,2026-12-01,800,confirmed\n",
    )

    with pytest.raises(ValueError, match="duplicate booking ID"):
        monthly_metrics(spark, source)


def test_monthly_metrics_requires_booking_columns(spark, tmp_path):
    source = write_csv(
        tmp_path / "missing-columns.csv",
        "booking_id,hotel_id,status\nb1,h1,confirmed\n",
    )

    with pytest.raises(ValueError, match="missing required columns"):
        monthly_metrics(spark, source)
