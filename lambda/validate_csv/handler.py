import csv
import io
import json
import os
from datetime import datetime, timezone
from urllib.parse import unquote_plus

import boto3

s3 = boto3.client("s3")
MAX_BYTES = 25 * 1024 * 1024
REQUIRED_COLUMNS = {
    "synthetic_bookings": {
        "booking_id", "hotel_id", "room_id", "check_in", "check_out",
        "nights", "adr", "total_price", "status",
    },
    "kaggle_hotel_demand": {
        "hotel", "is_canceled", "lead_time", "arrival_date_year",
        "arrival_date_month", "arrival_date_day_of_month",
        "stays_in_weekend_nights", "stays_in_week_nights",
        "adults", "children", "babies", "adr",
    },
}


def _report(bucket, key, report):
    output_bucket = os.environ.get("VALIDATION_BUCKET", bucket)
    prefix = os.environ.get("VALIDATION_PREFIX", "validation/").strip("/")
    report_key = f"{prefix}/{key}.validation.json"
    s3.put_object(
        Bucket=output_bucket,
        Key=report_key,
        Body=json.dumps(report, separators=(",", ":"), ensure_ascii=True).encode("utf-8"),
        ContentType="application/json",
        ServerSideEncryption="AES256",
    )


def handler(event, _context):
    outcomes = []
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = unquote_plus(record["s3"]["object"]["key"])
        if not key.lower().endswith(".csv"):
            continue
        report = {
            "source": "s3-upload",
            "key": key,
            "checkedAt": datetime.now(timezone.utc).isoformat(),
            "valid": False,
            "datasetType": None,
            "rows": None,
            "error": None,
        }
        try:
            response = s3.get_object(Bucket=bucket, Key=key)
            if response["ContentLength"] > MAX_BYTES:
                raise ValueError("CSV exceeds the 25 MB validation limit")
            body = response["Body"].read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ValueError("CSV exceeds the 25 MB validation limit")
            text = body.decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(text))
            columns = set(reader.fieldnames or [])
            if not columns:
                raise ValueError("CSV header row is missing")
            matches = [
                (name, required)
                for name, required in REQUIRED_COLUMNS.items()
                if required.issubset(columns)
            ]
            report["datasetType"] = matches[0][0] if matches else None
            report["missingColumns"] = (
                sorted(matches[0][1] - columns)
                if matches
                else {
                    name: sorted(required - columns)
                    for name, required in REQUIRED_COLUMNS.items()
                }
            )
            report["rows"] = sum(1 for _ in reader)
            report["columnCount"] = len(columns)
            report["valid"] = bool(matches)
        except (UnicodeDecodeError, csv.Error, OSError, ValueError) as exc:
            report["error"] = str(exc)
        _report(bucket, key, report)
        outcomes.append({"key": key, "valid": report["valid"]})
    return {"validated": len(outcomes), "results": outcomes}
