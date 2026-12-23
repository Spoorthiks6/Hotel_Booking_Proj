from bson import ObjectId

from app.config import settings
from app.services import object_storage
from tests.conftest import assign_hotel_access, register


class FakeS3:
    def __init__(self):
        self.objects = {}

    def put_object(self, **kwargs):
        self.objects[kwargs["Key"]] = kwargs["Body"]

    def get_object(self, **kwargs):
        class Body:
            def __init__(self, value):
                self.value = value

            def read(self):
                return self.value

            def close(self):
                return None

        return {"Body": Body(self.objects[kwargs["Key"]])}

    def generate_presigned_url(self, operation, Params, ExpiresIn):
        return f"https://signed.example/{Params['Key']}?expires={ExpiresIn}"


def test_staff_image_upload_uses_private_s3_and_returns_temporary_url(api, monkeypatch):
    client, database = api
    staff, token = register(client, "media-staff@example.com", role="staff")
    hotel_id = ObjectId()
    database.hotels.insert_one(
        {"_id": hotel_id, "owner": ObjectId(staff["id"]), "images": []}
    )
    assign_hotel_access(database, ObjectId(staff["id"]), hotel_id)
    fake_s3 = FakeS3()
    monkeypatch.setattr(settings, "s3_bucket", "private-test-bucket")
    monkeypatch.setattr(object_storage, "_client", lambda: fake_s3)

    response = client.post(
        "/api/media/images",
        data={"hotelId": str(hotel_id), "scope": "hotel"},
        files={"file": ("front.webp", b"RIFF\x04\x00\x00\x00WEBPdata", "image/webp")},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["attached"] is True
    assert body["image"].startswith(f"s3://media/hotels/{hotel_id}/")
    assert body["url"].startswith("https://signed.example/media/hotels/")
    stored_hotel = database.hotels.find_one({"_id": hotel_id})
    assert stored_hotel["images"] == [body["image"]]
    assert next(iter(fake_s3.objects)).startswith(f"media/hotels/{hotel_id}/")

    details = client.get(f"/api/hotels/{hotel_id}")
    assert details.status_code == 200
    assert details.json()["hotel"]["imageUrls"] == [body["url"]]


def test_media_upload_enforces_staff_role_and_hotel_ownership(api, monkeypatch):
    client, database = api
    _, customer_token = register(client, "media-customer@example.com")
    owner, _ = register(client, "media-owner-staff@example.com", role="staff")
    _, other_token = register(
        client,
        "media-other-staff@example.com",
        role="staff",
    )
    hotel_id = ObjectId()
    database.hotels.insert_one(
        {"_id": hotel_id, "owner": ObjectId(owner["id"]), "images": []}
    )
    assign_hotel_access(database, ObjectId(owner["id"]), hotel_id)
    monkeypatch.setattr(settings, "s3_bucket", "private-test-bucket")
    monkeypatch.setattr(object_storage, "_client", lambda: FakeS3())

    customer_response = client.post(
        "/api/media/images",
        data={"hotelId": str(hotel_id), "scope": "hotel"},
        files={"file": ("photo.jpg", b"\xff\xd8\xffimage", "image/jpeg")},
        headers={"Authorization": f"Bearer {customer_token}"},
    )
    other_hotel_response = client.post(
        "/api/media/images",
        data={"hotelId": str(hotel_id), "scope": "hotel"},
        files={"file": ("photo.jpg", b"\xff\xd8\xffimage", "image/jpeg")},
        headers={"Authorization": f"Bearer {other_token}"},
    )

    assert customer_response.status_code == 403
    assert other_hotel_response.status_code == 403


def test_image_references_cannot_be_attached_across_hotel_boundaries(api, monkeypatch):
    client, database = api
    staff, token = register(client, "media-owner@example.com", role="staff")
    hotel_id = ObjectId()
    database.hotels.insert_one(
        {
            "_id": hotel_id,
            "owner": ObjectId(staff["id"]),
            "name": "Owned",
            "location": {"city": "Pune", "country": "India"},
            "images": [],
        }
    )
    assign_hotel_access(database, ObjectId(staff["id"]), hotel_id)
    monkeypatch.setattr(settings, "s3_bucket", "private-test-bucket")

    response = client.put(
        f"/api/hotels/{hotel_id}",
        json={"images": ["s3://media/hotels/different-hotel/stolen.jpg"]},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert database.hotels.find_one({"_id": hotel_id})["images"] == []


def test_image_upload_rejects_mime_content_mismatch(api, monkeypatch):
    client, database = api
    staff, token = register(client, "media-invalid-image@example.com", role="staff")
    hotel_id = ObjectId()
    database.hotels.insert_one(
        {"_id": hotel_id, "owner": ObjectId(staff["id"]), "images": []}
    )
    assign_hotel_access(database, ObjectId(staff["id"]), hotel_id)
    monkeypatch.setattr(settings, "s3_bucket", "private-test-bucket")
    fake_s3 = FakeS3()
    monkeypatch.setattr(object_storage, "_client", lambda: fake_s3)

    response = client.post(
        "/api/media/images",
        data={"hotelId": str(hotel_id), "scope": "hotel"},
        files={"file": ("photo.jpg", b"not-an-image", "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert fake_s3.objects == {}


def test_report_storage_round_trip_stays_with_hotel_owner(api, monkeypatch):
    client, database = api
    staff, token = register(client, "media-report-owner@example.com", role="staff")
    other_staff, other_token = register(
        client,
        "media-report-other@example.com",
        role="staff",
    )
    hotel_id = ObjectId()
    database.hotels.insert_one(
        {
            "_id": hotel_id,
            "owner": ObjectId(staff["id"]),
            "name": "Stored Report Hotel",
            "location": {"city": "Mumbai"},
        }
    )
    assign_hotel_access(database, ObjectId(staff["id"]), hotel_id)
    monkeypatch.setattr(settings, "s3_bucket", "private-test-bucket")
    fake_s3 = FakeS3()
    monkeypatch.setattr(object_storage, "_client", lambda: fake_s3)

    from app.database.postgres import get_postgres_connection
    from tests.unit.test_ai import FakeReportConnection

    monkeypatch.setattr(settings, "ai_api_key", "")
    client.app.dependency_overrides[get_postgres_connection] = lambda: FakeReportConnection()
    created = client.post(
        "/api/ai/reports",
        json={
            "hotelId": str(hotel_id),
            "fromDate": "2026-12-01",
            "toDate": "2026-12-01",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    listed = client.get(
        "/api/ai/reports",
        headers={"Authorization": f"Bearer {token}"},
    )
    other_list = client.get(
        "/api/ai/reports",
        headers={"Authorization": f"Bearer {other_token}"},
    )

    assert created.status_code == 200
    assert created.json()["stored"] is True
    assert listed.status_code == 200
    assert listed.json()["stored"] is True
    assert len(listed.json()["reports"]) == 1
    assert listed.json()["reports"][0]["fromDate"] == "2026-12-01"
    assert listed.json()["reports"][0]["toDate"] == "2026-12-01"
    assert listed.json()["reports"][0]["report"] == created.json()["report"]
    assert other_list.status_code == 200
    assert other_list.json()["reports"] == []
    assert all(key.startswith("reports/hotels/") for key in fake_s3.objects)
