from datetime import datetime, timezone

import mongomock
import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app.config import settings
from app.main import create_app


@pytest.fixture
def api(monkeypatch):
    database = mongomock.MongoClient(tz_aware=False).hotel_booking_test
    monkeypatch.setattr(settings, "jwt_secret", "phase-one-test-secret-with-sufficient-length")
    with TestClient(create_app(database=database)) as client:
        yield client, database


def register(client: TestClient, email: str, role: str = "customer") -> tuple[dict, str]:
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Test User",
            "email": email,
            "password": "secure-test-password",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    if role != "customer":
        client.app.state.database.users.update_one(
            {"_id": ObjectId(body["user"]["id"])},
            {"$set": {"role": role}},
        )
        body["user"]["role"] = role
    return body["user"], body["token"]


def assign_hotel_access(database, staff_user_id: ObjectId, hotel_id: ObjectId) -> None:
    database["staff_hotel_assignments"].update_one(
        {"staffUserId": staff_user_id, "hotelId": hotel_id},
        {
            "$setOnInsert": {
                "assignedByUserId": None,
                "source": "test_fixture",
                "createdAt": datetime.now(timezone.utc).replace(tzinfo=None),
                "isActive": True,
            }
        },
        upsert=True,
    )
