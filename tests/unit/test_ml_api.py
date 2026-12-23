from datetime import datetime, timedelta, timezone

from bson import ObjectId

from app.config import settings
from app.ml.features import CANCELLATION_FEATURES, GUEST_CLUSTER_FEATURES
from app.routers import ml as ml_router
from tests.conftest import assign_hotel_access, register


def _create_staff_hotel(client, database, email):
    staff, token = register(client, email, role="staff")
    hotel_id = ObjectId()
    database.hotels.insert_one(
        {
            "_id": hotel_id,
            "name": "ML Test Hotel",
            "owner": ObjectId(staff["id"]),
            "location": {"city": "Test City", "country": "Test Country"},
            "starRating": 4,
        }
    )
    assign_hotel_access(database, ObjectId(staff["id"]), hotel_id)
    return hotel_id, token


def test_price_suggestion_uses_rule_based_fallback_when_model_is_missing(
    api,
    monkeypatch,
    tmp_path,
) -> None:
    client, database = api
    hotel_id, token = _create_staff_hotel(client, database, "ml-price-staff@example.com")
    room_id = ObjectId()
    database.rooms.insert_one(
        {
            "_id": room_id,
            "hotel": hotel_id,
            "roomNumber": "ML-101",
            "type": "double",
            "capacity": 2,
            "basePrice": 5000,
            "isBlocked": False,
        }
    )
    monkeypatch.setattr(settings, "ml_model_dir", str(tmp_path))

    response = client.post(
        f"/api/ml/hotels/{hotel_id}/price-suggestion",
        json={"roomId": str(room_id), "checkIn": "2026-12-10"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["source"] == "rule_based"
    assert response.json()["fallbackReason"] == "model_missing"
    assert response.json()["suggestedPrice"] == 5000


def test_price_suggestion_uses_model_prediction_when_available(api, monkeypatch) -> None:
    client, database = api
    hotel_id, token = _create_staff_hotel(client, database, "ml-model-staff@example.com")
    room_id = ObjectId()
    database.rooms.insert_one(
        {
            "_id": room_id,
            "hotel": hotel_id,
            "roomNumber": "ML-103",
            "type": "deluxe",
            "capacity": 3,
            "basePrice": 5000,
            "isBlocked": False,
        }
    )

    class FakeRegressor:
        def predict(self, frame):
            self.columns = list(frame.columns)
            return [4321.987]

    regressor = FakeRegressor()
    monkeypatch.setattr(
        ml_router,
        "load_artifact",
        lambda name: {"estimator": regressor} if name == "regression" else None,
    )

    response = client.post(
        f"/api/ml/hotels/{hotel_id}/price-suggestion",
        json={"roomId": str(room_id), "checkIn": "2026-12-10"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["source"] == "model"
    assert response.json()["suggestedPrice"] == 4321.99
    assert set(regressor.columns) == {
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
    }


def test_missing_cancellation_and_segmentation_models_are_reported_without_failing(
    api,
    monkeypatch,
    tmp_path,
) -> None:
    client, database = api
    hotel_id, token = _create_staff_hotel(client, database, "ml-missing-staff@example.com")
    booking_id = ObjectId()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    database.bookings.insert_one(
        {
            "_id": booking_id,
            "hotel": hotel_id,
            "room": ObjectId(),
            "customer": ObjectId(),
            "checkIn": now + timedelta(days=14),
            "checkOut": now + timedelta(days=16),
            "createdAt": now,
            "nights": 2,
            "status": "confirmed",
            "totalPrice": 4000,
        }
    )
    monkeypatch.setattr(settings, "ml_model_dir", str(tmp_path))
    headers = {"Authorization": f"Bearer {token}"}

    cancellation = client.post(
        f"/api/ml/hotels/{hotel_id}/cancellation-risk",
        json={"bookingIds": [str(booking_id)]},
        headers=headers,
    )
    segments = client.get(
        f"/api/ml/hotels/{hotel_id}/guest-segments",
        headers=headers,
    )

    assert cancellation.status_code == 200
    assert cancellation.json()["modelAvailable"] is False
    assert cancellation.json()["predictions"][0]["cancellationProbability"] is None
    assert segments.status_code == 200
    assert segments.json() == {
        "modelAvailable": False,
        "segments": [],
        "fallbackReason": "model_missing",
    }


def test_guest_segments_returns_aggregated_named_cluster_without_personal_data(
    api,
    monkeypatch,
) -> None:
    client, database = api
    hotel_id, token = _create_staff_hotel(client, database, "ml-segment-staff@example.com")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    check_in = now + timedelta(days=20)
    database.bookings.insert_one(
        {
            "_id": ObjectId(),
            "hotel": hotel_id,
            "room": ObjectId(),
            "customer": ObjectId(),
            "checkIn": check_in,
            "checkOut": check_in + timedelta(days=2),
            "createdAt": now,
            "nights": 2,
            "totalPrice": 6000,
            "status": "confirmed",
        }
    )

    class FakeClusterer:
        def predict(self, frame):
            self.columns = list(frame.columns)
            return [2]

    clusterer = FakeClusterer()
    monkeypatch.setattr(
        ml_router,
        "load_artifact",
        lambda name: {
            "estimator": clusterer,
            "cluster_names": {"2": "Low-cancellation guests"},
            "selected_k": 4,
        }
        if name == "guest_segmentation"
        else None,
    )

    response = client.get(
        f"/api/ml/hotels/{hotel_id}/guest-segments",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["segments"][0]["name"] == "Low-cancellation guests"
    assert body["segments"][0]["guestCount"] == 1
    assert clusterer.columns == list(GUEST_CLUSTER_FEATURES)


def test_cancellation_risk_uses_booking_features_without_personal_attributes(
    api,
    monkeypatch,
) -> None:
    client, database = api
    hotel_id, token = _create_staff_hotel(client, database, "ml-risk-staff@example.com")
    room_id = ObjectId()
    customer_id = ObjectId()
    created_at = datetime.now(timezone.utc).replace(tzinfo=None)
    check_in = created_at + timedelta(days=30)
    database.rooms.insert_one(
        {
            "_id": room_id,
            "hotel": hotel_id,
            "roomNumber": "ML-102",
            "type": "suite",
            "capacity": 4,
            "basePrice": 9000,
            "isBlocked": False,
        }
    )
    booking_id = ObjectId()
    database.bookings.insert_one(
        {
            "_id": booking_id,
            "hotel": hotel_id,
            "room": room_id,
            "customer": customer_id,
            "checkIn": check_in,
            "checkOut": check_in + timedelta(days=3),
            "createdAt": created_at,
            "nights": 3,
            "adults": 2,
            "children": 1,
            "basePrice": 9000,
            "totalPrice": 27000,
            "status": "confirmed",
            "cancelledAt": None,
        }
    )

    class FakeClassifier:
        classes_ = [0, 1]

        def predict_proba(self, frame):
            self.columns = list(frame.columns)
            return [[0.7, 0.3]]

    classifier = FakeClassifier()
    monkeypatch.setattr(
        ml_router,
        "load_artifact",
        lambda name: {"estimator": classifier} if name == "cancellation" else None,
    )

    response = client.post(
        f"/api/ml/hotels/{hotel_id}/cancellation-risk",
        json={"bookingIds": [str(booking_id)]},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["modelAvailable"] is True
    assert response.json()["predictions"][0]["cancellationProbability"] == 0.3
    assert classifier.columns == list(CANCELLATION_FEATURES)
    assert not {"name", "email", "customer", "status", "cancelledAt"} & set(classifier.columns)
