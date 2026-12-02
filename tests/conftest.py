import mongomock
import pytest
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
            "role": role,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return body["user"], body["token"]
