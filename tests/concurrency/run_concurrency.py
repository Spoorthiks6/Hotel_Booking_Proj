#!/usr/bin/env python3
"""Fire 200 concurrent requests against one room and persist the measured result."""

import asyncio
import json
import os
from datetime import date, datetime, time, timezone
from pathlib import Path

import httpx
from bson import ObjectId
from pymongo import MongoClient


async def run() -> dict:
    api_base = os.getenv("API_BASE_URL", "http://localhost:8000/api").rstrip("/")
    email = os.environ["CONCURRENCY_EMAIL"]
    password = os.environ["CONCURRENCY_PASSWORD"]
    room_id = os.environ["CONCURRENCY_ROOM_ID"]
    mongo_uri = os.environ["MONGODB_URI"]
    database_name = os.getenv("MONGODB_DATABASE", "hotel_booking")
    check_in = date.fromisoformat(os.environ["CONCURRENCY_CHECK_IN"])
    check_out = date.fromisoformat(os.environ["CONCURRENCY_CHECK_OUT"])
    if check_in <= datetime.now(timezone.utc).date() or check_out <= check_in:
        raise ValueError("Choose future check-in and later check-out dates")

    async with httpx.AsyncClient(timeout=30, limits=httpx.Limits(max_connections=200)) as client:
        response = await client.post(f"{api_base}/auth/login", json={"email": email, "password": password})
        response.raise_for_status()
        token = response.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        payload = {
            "roomId": str(room_id),
            "checkIn": check_in.isoformat(),
            "checkOut": check_out.isoformat(),
            "adults": 1,
        }
        responses = await asyncio.gather(
            *(client.post(f"{api_base}/bookings", json=payload, headers=headers) for _ in range(200))
        )
        history_response = await client.get(f"{api_base}/bookings/me", headers=headers)
        history_response.raise_for_status()

    successes = sum(response.status_code == 201 for response in responses)
    conflicts = sum(response.status_code == 409 for response in responses)
    unexpected = [
        {"status": response.status_code, "body": response.text[:500]}
        for response in responses
        if response.status_code not in {201, 409}
    ]
    matching_bookings = [
        booking
        for booking in history_response.json()
        if booking.get("room", {}).get("_id") == room_id
        and booking.get("status") != "cancelled"
        and datetime.fromisoformat(booking["checkIn"].replace("Z", "+00:00")).date() < check_out
        and datetime.fromisoformat(booking["checkOut"].replace("Z", "+00:00")).date() > check_in
    ]
    mongo = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    database = mongo[database_name]
    room_object_id = ObjectId(room_id)
    check_in_datetime = datetime.combine(check_in, time.min)
    check_out_datetime = datetime.combine(check_out, time.min)
    room_range = {
        "room": room_object_id,
        "checkIn": {"$lt": check_out_datetime},
        "checkOut": {"$gt": check_in_datetime},
        "status": {"$ne": "cancelled"},
    }
    active_overlapping_bookings = database.bookings.count_documents(room_range)
    lock_filter = {
        "room": room_object_id,
        "date": {"$gte": check_in_datetime, "$lt": check_out_datetime},
    }
    date_lock_count = database.roomdatelocks.count_documents(lock_filter)
    duplicate_lock_nights = list(
        database.roomdatelocks.aggregate(
            [
                {"$match": lock_filter},
                {"$group": {"_id": "$date", "count": {"$sum": 1}}},
                {"$match": {"count": {"$gt": 1}}},
            ]
        )
    )
    lock_indexes = database.roomdatelocks.index_information().values()
    has_unique_room_date_index = any(
        index.get("key") == [("room", 1), ("date", 1)] and index.get("unique") is True
        for index in lock_indexes
    )
    mongo.close()
    result = {
        "concurrent_requests": len(responses),
        "succeeded": successes,
        "conflicts": conflicts,
        "unexpected_responses": unexpected,
        "room_id": str(room_id),
        "check_in": check_in.isoformat(),
        "check_out": check_out.isoformat(),
        "active_matching_bookings_visible_to_test_user": len(matching_bookings),
        "active_overlapping_bookings_in_mongodb": active_overlapping_bookings,
        "date_locks_in_mongodb": date_lock_count,
        "duplicate_lock_nights_in_mongodb": len(duplicate_lock_nights),
        "unique_room_date_index_present": has_unique_room_date_index,
        "passed": (
            successes == 1
            and conflicts == 199
            and not unexpected
            and len(matching_bookings) == 1
            and active_overlapping_bookings == 1
            and date_lock_count == (check_out - check_in).days
            and not duplicate_lock_nights
            and has_unique_room_date_index
        ),
    }
    output = Path(os.getenv("CONCURRENCY_RESULT_PATH", "docs/concurrency_test_results.json"))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if not result["passed"]:
        raise AssertionError(f"Concurrency guarantee failed; see {output}")
    return result


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()), indent=2))
