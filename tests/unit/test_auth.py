from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import jwt
from starlette.responses import RedirectResponse

from app.routers import auth as auth_router
from app.utils.auth import hash_password
from tests.conftest import register


def test_register_login_and_me_normalize_email_and_hide_password(api) -> None:
    client, database = api
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Customer",
            "email": "Guest.Example@example.com",
            "password": "secure-test-password",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["user"]["email"] == "guest.example@example.com"
    assert "passwordHash" not in body["user"]
    stored = database.users.find_one({"email": "guest.example@example.com"})
    assert stored["passwordHash"] != "secure-test-password"

    login = client.post(
        "/api/auth/login",
        json={"email": "GUEST.EXAMPLE@EXAMPLE.COM", "password": "secure-test-password"},
    )
    assert login.status_code == 200
    me = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {login.json()['token']}"},
    )
    assert me.status_code == 200
    assert me.json()["user"]["id"] == body["user"]["id"]


def test_auth_rejects_bad_credentials_and_missing_token(api) -> None:
    client, _ = api
    register(client, "customer@example.com")

    bad_login = client.post(
        "/api/auth/login",
        json={"email": "customer@example.com", "password": "wrong-password"},
    )
    missing_token = client.get("/api/auth/me")
    assert bad_login.status_code == 401
    assert missing_token.status_code == 401
    assert bad_login.json()["message"] == "Invalid email or password"


def test_login_migrates_existing_mongoose_password_and_accepts_legacy_jwt(api) -> None:
    client, database = api
    legacy_password_hash = hash_password("legacy-password")
    result = database.users.insert_one(
        {
            "name": "Legacy Customer",
            "email": "legacy@example.com",
            "password": legacy_password_hash,
            "role": "customer",
            "hotel": None,
        }
    )

    login = client.post(
        "/api/auth/login",
        json={"email": "legacy@example.com", "password": "legacy-password"},
    )
    assert login.status_code == 200
    migrated = database.users.find_one({"_id": result.inserted_id})
    assert migrated["passwordHash"] != "legacy-password"
    assert "password" not in migrated

    legacy_token = jwt.encode(
        {"id": str(result.inserted_id), "role": "customer"},
        "phase-one-test-secret-with-sufficient-length",
        algorithm="HS256",
    )
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {legacy_token}"})
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "legacy@example.com"


def test_google_oauth_creates_customer_and_returns_app_token(api, monkeypatch) -> None:
    client, database = api
    profile = {
        "sub": "google-user-123",
        "email": "Google.User@example.com",
        "email_verified": True,
        "name": "Google User",
    }

    class FakeGoogle:
        async def authorize_redirect(self, request, redirect_uri):
            request.session["state"] = "test-state"
            return RedirectResponse("https://accounts.google.test/authorize")

        async def authorize_access_token(self, request):
            assert request.session["state"] == "test-state"
            return {"userinfo": profile}

    monkeypatch.setattr(
        auth_router,
        "google_oauth",
        SimpleNamespace(google=FakeGoogle()),
    )
    monkeypatch.setattr(auth_router.settings, "google_client_id", "client-id")
    monkeypatch.setattr(auth_router.settings, "google_client_secret", "client-secret")

    start = client.get("/api/auth/google", follow_redirects=False)
    assert start.status_code == 307
    callback = client.get(
        "/api/auth/google/callback?code=authorization-code&state=test-state",
        follow_redirects=False,
    )

    assert callback.status_code == 303
    location = urlsplit(callback.headers["location"])
    assert location.path == "/oauth/callback"
    access_token = parse_qs(location.fragment)["access_token"][0]
    authenticated = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert authenticated.status_code == 200
    assert authenticated.json()["user"]["email"] == "google.user@example.com"
    assert authenticated.json()["user"]["role"] == "customer"
    stored = database.users.find_one({"googleId": "google-user-123"})
    assert stored["email"] == "google.user@example.com"
    assert "passwordHash" not in stored


def test_google_oauth_redirects_with_clear_error_when_unconfigured(api, monkeypatch) -> None:
    client, _ = api
    monkeypatch.setattr(auth_router.settings, "google_client_id", "")
    monkeypatch.setattr(auth_router.settings, "google_client_secret", "")

    response = client.get("/api/auth/google", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"].endswith("/login?oauth_error=not_configured")


def test_google_oauth_rejects_callback_without_session_state(api, monkeypatch) -> None:
    client, _ = api
    monkeypatch.setattr(auth_router.settings, "google_client_id", "client-id")
    monkeypatch.setattr(auth_router.settings, "google_client_secret", "client-secret")

    response = client.get(
        "/api/auth/google/callback?code=authorization-code&state=forged-state",
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert "oauth_error=provider_failed" in response.headers["location"]


def test_google_oauth_links_verified_email_without_changing_staff_access(api, monkeypatch) -> None:
    client, database = api
    register(client, "staff@example.com", role="staff")
    database.users.update_one(
        {"email": "staff@example.com"},
        {"$set": {"hotel": "existing-hotel"}},
    )

    class FakeGoogle:
        async def authorize_access_token(self, request):
            return {
                "userinfo": {
                    "sub": "google-staff-123",
                    "email": "staff@example.com",
                    "email_verified": True,
                    "name": "Existing Staff",
                }
            }

    monkeypatch.setattr(
        auth_router,
        "google_oauth",
        SimpleNamespace(google=FakeGoogle()),
    )
    monkeypatch.setattr(auth_router.settings, "google_client_id", "client-id")
    monkeypatch.setattr(auth_router.settings, "google_client_secret", "client-secret")

    callback = client.get(
        "/api/auth/google/callback?code=authorization-code&state=test-state",
        follow_redirects=False,
    )

    assert callback.status_code == 303
    staff = database.users.find_one({"email": "staff@example.com"})
    assert staff["role"] == "staff"
    assert staff["hotel"] == "existing-hotel"
    assert staff["googleId"] == "google-staff-123"
    assert "passwordHash" in staff


def test_google_oauth_requires_verified_email_and_rejects_conflicting_link(api, monkeypatch) -> None:
    client, database = api
    database.users.insert_one(
        {
            "name": "Linked User",
            "email": "linked@example.com",
            "googleId": "different-google-id",
            "role": "customer",
            "hotel": None,
        }
    )
    profile = {
        "sub": "new-google-id",
        "email": "unverified@example.com",
        "email_verified": False,
        "name": "Unverified",
    }

    class FakeGoogle:
        async def authorize_access_token(self, request):
            return {"userinfo": profile}

    monkeypatch.setattr(
        auth_router,
        "google_oauth",
        SimpleNamespace(google=FakeGoogle()),
    )
    monkeypatch.setattr(auth_router.settings, "google_client_id", "client-id")
    monkeypatch.setattr(auth_router.settings, "google_client_secret", "client-secret")

    unverified = client.get(
        "/api/auth/google/callback?code=authorization-code&state=test-state",
        follow_redirects=False,
    )
    assert "oauth_error=invalid_profile" in unverified.headers["location"]
    assert database.users.find_one({"email": "unverified@example.com"}) is None

    profile.update(email="linked@example.com", email_verified=True)
    conflict = client.get(
        "/api/auth/google/callback?code=authorization-code&state=test-state",
        follow_redirects=False,
    )
    assert "oauth_error=account_conflict" in conflict.headers["location"]
    assert (
        database.users.find_one({"email": "linked@example.com"})["googleId"]
        == "different-google-id"
    )
