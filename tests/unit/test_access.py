from datetime import datetime

from bson import ObjectId

from app.database.mongo import create_indexes
from tests.conftest import register


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_public_registration_rejects_role_override(api) -> None:
    client, database = api

    response = client.post(
        "/api/auth/register",
        json={
            "name": "Attempted Admin",
            "email": "attempted-admin@example.com",
            "password": "secure-test-password",
            "role": "admin",
        },
    )

    assert response.status_code == 422
    assert database.users.find_one({"email": "attempted-admin@example.com"}) is None


def test_admin_and_head_admin_access_management_rules(api) -> None:
    client, database = api
    customer, customer_token = register(client, "self-promotion@example.com")
    head_admin, head_token = register(client, "head@example.com", role="head_admin")

    self_promotion = client.patch(
        f"/api/access/users/{customer['id']}/role",
        json={"role": "admin"},
        headers=_headers(customer_token),
    )
    assert self_promotion.status_code == 403

    created_admin = client.post(
        "/api/access/admins",
        json={
            "name": "Operations Admin",
            "email": "admin@example.com",
            "password": "secure-test-password",
        },
        headers=_headers(head_token),
    )
    assert created_admin.status_code == 201
    admin_id = created_admin.json()["id"]
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "secure-test-password"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["token"]

    forbidden_admin_create = client.post(
        "/api/access/admins",
        json={
            "name": "Second Admin",
            "email": "second-admin@example.com",
            "password": "secure-test-password",
        },
        headers=_headers(admin_token),
    )
    assert forbidden_admin_create.status_code == 403

    self_role_change = client.patch(
        f"/api/access/users/{head_admin['id']}/role",
        json={"role": "admin"},
        headers=_headers(head_token),
    )
    assert self_role_change.status_code == 403

    last_head_deactivation = client.post(
        f"/api/access/users/{head_admin['id']}/deactivate",
        headers=_headers(head_token),
    )
    assert last_head_deactivation.status_code == 409
    assert database.users.find_one({"_id": ObjectId(head_admin["id"])})["isActive"] is True

    admin_role_change = client.patch(
        f"/api/access/users/{admin_id}/role",
        json={"role": "head_admin"},
        headers=_headers(admin_token),
    )
    assert admin_role_change.status_code == 403
    assert database["access_audit"].count_documents({"action": "user_created"}) == 1


def test_assignment_revocation_takes_effect_even_for_legacy_owner(api) -> None:
    client, database = api
    _, head_token = register(client, "access-head@example.com", role="head_admin")

    created_staff = client.post(
        "/api/access/staff",
        json={
            "name": "Assigned Staff",
            "email": "assigned-staff@example.com",
            "password": "secure-test-password",
        },
        headers=_headers(head_token),
    )
    assert created_staff.status_code == 201
    staff_id = created_staff.json()["id"]
    hotel_id = ObjectId()
    database.hotels.insert_one(
        {
            "_id": hotel_id,
            "name": "Assigned Hotel",
            "owner": ObjectId(staff_id),
            "location": {"city": "Pune"},
            "createdAt": datetime(2026, 1, 1),
        }
    )
    create_indexes(database)

    staff_login = client.post(
        "/api/auth/login",
        json={"email": "assigned-staff@example.com", "password": "secure-test-password"},
    )
    assert staff_login.status_code == 200
    staff_token = staff_login.json()["token"]
    assert database["staff_hotel_assignments"].find_one(
        {"staffUserId": ObjectId(staff_id), "hotelId": hotel_id}
    ) is not None

    allowed = client.put(
        f"/api/hotels/{hotel_id}",
        json={"description": "Staff access is active."},
        headers=_headers(staff_token),
    )
    assert allowed.status_code == 200

    removed = client.delete(
        f"/api/access/staff/{staff_id}/hotels/{hotel_id}",
        headers=_headers(head_token),
    )
    assert removed.status_code == 200
    denied = client.put(
        f"/api/hotels/{hotel_id}",
        json={"description": "This update must now be rejected."},
        headers=_headers(staff_token),
    )
    assert denied.status_code == 403
    create_indexes(database)
    still_denied = client.put(
        f"/api/hotels/{hotel_id}",
        json={"description": "Revoked access must stay revoked after restart."},
        headers=_headers(staff_token),
    )
    assert still_denied.status_code == 403
    reassigned = client.put(
        f"/api/access/staff/{staff_id}/hotels/{hotel_id}",
        headers=_headers(head_token),
    )
    assert reassigned.status_code == 200
    allowed_again = client.put(
        f"/api/hotels/{hotel_id}",
        json={"description": "Access was explicitly restored."},
        headers=_headers(staff_token),
    )
    assert allowed_again.status_code == 200


def test_admin_can_assign_staff_but_cannot_grant_all_hotels(api) -> None:
    client, database = api
    _, head_token = register(client, "assign-head@example.com", role="head_admin")
    admin = client.post(
        "/api/access/admins",
        json={
            "name": "Property Admin",
            "email": "property-admin@example.com",
            "password": "secure-test-password",
        },
        headers=_headers(head_token),
    )
    assert admin.status_code == 201
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "property-admin@example.com", "password": "secure-test-password"},
    )
    admin_token = admin_login.json()["token"]
    staff = client.post(
        "/api/access/staff",
        json={
            "name": "Property Staff",
            "email": "property-staff@example.com",
            "password": "secure-test-password",
        },
        headers=_headers(admin_token),
    )
    assert staff.status_code == 201
    hotel_id = ObjectId()
    database.hotels.insert_one({"_id": hotel_id, "name": "Property", "owner": ObjectId()})
    second_hotel_id = ObjectId()
    database.hotels.insert_one(
        {"_id": second_hotel_id, "name": "Unassigned Property", "owner": ObjectId()}
    )

    assigned = client.put(
        f"/api/access/staff/{staff.json()['id']}/hotels/{hotel_id}",
        headers=_headers(admin_token),
    )
    assert assigned.status_code == 200
    forbidden = client.patch(
        f"/api/access/users/{staff.json()['id']}/all-hotels",
        json={"enabled": True},
        headers=_headers(admin_token),
    )
    assert forbidden.status_code == 403
    grant = client.patch(
        f"/api/access/users/{staff.json()['id']}/all-hotels",
        json={"enabled": True},
        headers=_headers(head_token),
    )
    assert grant.status_code == 200
    assert grant.json()["allHotelsAccess"] is True
    staff_login = client.post(
        "/api/auth/login",
        json={"email": "property-staff@example.com", "password": "secure-test-password"},
    )
    accessible_hotels = client.get(
        "/api/users/hotels",
        headers=_headers(staff_login.json()["token"]),
    ).json()
    assert {hotel["_id"] for hotel in accessible_hotels} == {
        str(hotel_id),
        str(second_hotel_id),
    }
    revoke = client.patch(
        f"/api/access/users/{staff.json()['id']}/all-hotels",
        json={"enabled": False},
        headers=_headers(head_token),
    )
    assert revoke.status_code == 200
    accessible_after_revoke = client.get(
        "/api/users/hotels",
        headers=_headers(staff_login.json()["token"]),
    ).json()
    assert [hotel["_id"] for hotel in accessible_after_revoke] == [str(hotel_id)]


def test_deactivated_account_cannot_use_existing_token(api) -> None:
    client, database = api
    _, head_token = register(client, "deactivate-head@example.com", role="head_admin")
    staff = client.post(
        "/api/access/staff",
        json={
            "name": "Inactive Staff",
            "email": "inactive-staff@example.com",
            "password": "secure-test-password",
        },
        headers=_headers(head_token),
    )
    staff_login = client.post(
        "/api/auth/login",
        json={"email": "inactive-staff@example.com", "password": "secure-test-password"},
    )
    staff_id = staff.json()["id"]

    deactivated = client.post(
        f"/api/access/users/{staff_id}/deactivate",
        headers=_headers(head_token),
    )
    assert deactivated.status_code == 200
    current_user = client.get(
        "/api/auth/me",
        headers=_headers(staff_login.json()["token"]),
    )
    assert current_user.status_code == 401
    assert database.users.find_one({"_id": ObjectId(staff_id)})["isActive"] is False
