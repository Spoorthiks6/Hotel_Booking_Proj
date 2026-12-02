#!/usr/bin/env python3
"""Aggregate synthetic booking CSV rows into monthly hotel Parquet metrics."""

import argparse
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.functions import (
    col,
    countDistinct,
    date_format,
    isnan,
    lit,
    lower,
    sum as spark_sum,
    trim,
    try_to_timestamp,
    when,
)

REQUIRED_COLUMNS = {"booking_id", "hotel_id", "check_in", "total_price", "status"}
VALID_STATUSES = ("confirmed", "completed", "cancelled")


def monthly_metrics(spark: SparkSession, input_path: Path) -> DataFrame:
    """Validate the source contract and return PII-free hotel/month aggregates."""
    source = (
        spark.read.option("header", True)
        .option("mode", "FAILFAST")
        .csv(str(input_path))
    )
    missing = sorted(REQUIRED_COLUMNS - set(source.columns))
    if missing:
        raise ValueError(f"Bookings CSV is missing required columns: {', '.join(missing)}")

    bookings = source.select(
        trim(col("booking_id")).alias("booking_id"),
        trim(col("hotel_id")).alias("hotel_id"),
        try_to_timestamp(
            trim(col("check_in")).substr(1, 10),
            lit("yyyy-MM-dd"),
        )
        .cast("date")
        .alias("stay_date"),
        trim(col("total_price")).cast("double").alias("total_price"),
        lower(trim(col("status"))).alias("status"),
    )
    invalid = bookings.filter(
        (col("booking_id").isNull())
        | (col("booking_id") == "")
        | (col("hotel_id").isNull())
        | (col("hotel_id") == "")
        | col("stay_date").isNull()
        | col("total_price").isNull()
        | isnan(col("total_price"))
        | (col("total_price") < 0)
        | (~col("status").isin(*VALID_STATUSES))
    )
    invalid_count = invalid.count()
    if invalid_count:
        raise ValueError(f"Bookings CSV contains {invalid_count} invalid row(s)")

    duplicate_count = (
        bookings.groupBy("booking_id").count().filter(col("count") > 1).count()
    )
    if duplicate_count:
        raise ValueError(f"Bookings CSV contains {duplicate_count} duplicate booking ID(s)")

    return bookings.groupBy(
        "hotel_id",
        date_format(col("stay_date"), "yyyy-MM").alias("month"),
    ).agg(
        countDistinct("booking_id").alias("booking_count"),
        spark_sum(when(col("status") == "cancelled", 1).otherwise(0))
        .cast("long")
        .alias("cancelled_count"),
        spark_sum(
            when(col("status") != "cancelled", col("total_price")).otherwise(0.0)
        )
        .alias("non_cancelled_revenue_inr"),
    )


def run_etl(
    input_path: Path,
    output_path: Path,
    master: str = "local[*]",
    overwrite: bool = False,
) -> None:
    if not input_path.is_file():
        raise FileNotFoundError(f"Bookings CSV does not exist: {input_path}")
    if input_path.resolve() == output_path.resolve():
        raise ValueError("Output path must not be the input CSV")

    spark = SparkSession.builder.appName("hotel-booking-monthly-etl").master(master).getOrCreate()
    try:
        metrics = monthly_metrics(spark, input_path)
        mode = "overwrite" if overwrite else "errorifexists"
        metrics.write.mode(mode).parquet(str(output_path))
    finally:
        spark.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/generated/bookings.csv"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/spark_outputs/hotel_monthly_metrics"),
    )
    parser.add_argument("--master", default="local[*]")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace the output directory if it already exists",
    )
    args = parser.parse_args()
    run_etl(args.input, args.output, args.master, args.overwrite)
    print(f"Monthly hotel metrics written as Parquet to {args.output}")


if __name__ == "__main__":
    main()
