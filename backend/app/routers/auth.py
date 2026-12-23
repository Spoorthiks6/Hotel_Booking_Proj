from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

from authlib.integrations.base_client.errors import OAuthError
from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError
from starlette.responses import RedirectResponse

from app.config import settings
from app.database.mongo import get_database
from app.database.serialization import public_user
from app.schemas.auth import LoginRequest, RegisterRequest
from app.utils.auth import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])
google_oauth = OAuth()
google_oauth.register(
    name="google",
    client_id=settings.google_client_id,
    client_secret=settings.google_client_secret,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)


class GoogleAccountConflict(Exception):
    pass


class InvalidGoogleProfile(Exception):
    pass


def _oauth_error_redirect(error: str) -> RedirectResponse:
    query = urlencode({"oauth_error": error})
    return RedirectResponse(
        f"{settings.frontend_url.rstrip('/')}/login?{query}",
        status_code=status.HTTP_303_SEE_OTHER,
    )


def _link_google_account(
    database: Database,
    user: dict[str, Any],
    google_id: str,
) -> dict[str, Any]:
    existing_google_id = user.get("googleId")
    if existing_google_id not in (None, google_id):
        raise GoogleAccountConflict

    try:
        result = database.users.update_one(
            {
                "_id": user["_id"],
                "$or": [
                    {"googleId": {"$exists": False}},
                    {"googleId": None},
                    {"googleId": google_id},
                ],
            },
            {
                "$set": {
                    "googleId": google_id,
                    "updatedAt": datetime.now(timezone.utc).replace(tzinfo=None),
                }
            },
        )
    except DuplicateKeyError as exc:
        linked_user = database.users.find_one({"googleId": google_id})
        if linked_user is not None:
            return linked_user
        raise GoogleAccountConflict from exc

    linked_user = database.users.find_one({"_id": user["_id"]})
    if result.matched_count and linked_user is not None:
        return linked_user
    if linked_user is not None and linked_user.get("googleId") == google_id:
        return linked_user
    raise GoogleAccountConflict


def _get_or_create_google_user(
    database: Database,
    profile: dict[str, Any],
) -> dict[str, Any]:
    google_id = profile.get("sub")
    email = profile.get("email")
    if (
        not isinstance(google_id, str)
        or not google_id
        or not isinstance(email, str)
        or not email.strip()
        or profile.get("email_verified") is not True
    ):
        raise InvalidGoogleProfile

    email = email.strip().lower()
    existing_google_user = database.users.find_one({"googleId": google_id})
    if existing_google_user is not None:
        return existing_google_user

    existing_email_user = database.users.find_one({"email": email})
    if existing_email_user is not None:
        return _link_google_account(database, existing_email_user, google_id)

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    name = profile.get("name")
    user = {
        "name": (
            name.strip()
            if isinstance(name, str) and name.strip()
            else email.split("@", 1)[0]
        ),
        "email": email,
        "googleId": google_id,
        "role": "customer",
        "hotel": None,
        "isActive": True,
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        result = database.users.insert_one(user)
    except DuplicateKeyError as exc:
        google_user = database.users.find_one({"googleId": google_id})
        if google_user is not None:
            return google_user
        email_user = database.users.find_one({"email": email})
        if email_user is not None:
            return _link_google_account(database, email_user, google_id)
        raise GoogleAccountConflict from exc
    user["_id"] = result.inserted_id
    return user


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, database: Database = Depends(get_database)) -> dict:
    email = str(payload.email).strip().lower()
    if database.users.find_one({"email": email}, {"_id": 1}):
        raise HTTPException(status_code=409, detail="Email already registered")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    user = {
        "name": payload.name,
        "email": email,
        "passwordHash": hash_password(payload.password),
        "role": "customer",
        "hotel": None,
        "isActive": True,
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        result = database.users.insert_one(user)
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=409, detail="Email already registered") from exc
    user["_id"] = result.inserted_id
    return {"user": public_user(user), "token": create_access_token(user)}


@router.post("/login")
def login(payload: LoginRequest, database: Database = Depends(get_database)) -> dict:
    email = str(payload.email).strip().lower()
    user = database.users.find_one({"email": email})
    if user is None or user.get("isActive", True) is not True:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    stored_hash = user.get("passwordHash") or user.get("password", "")
    if not verify_password(payload.password, stored_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if "passwordHash" not in user and "password" in user:
        migrated_hash = hash_password(payload.password)
        database.users.update_one(
            {"_id": user["_id"]},
            {"$set": {"passwordHash": migrated_hash}, "$unset": {"password": ""}},
        )
        user["passwordHash"] = migrated_hash
        user.pop("password", None)
    return {"user": public_user(user), "token": create_access_token(user)}


@router.get("/google", name="google_login")
async def google_login(request: Request) -> RedirectResponse:
    if not settings.google_client_id or not settings.google_client_secret:
        return _oauth_error_redirect("not_configured")
    return await google_oauth.google.authorize_redirect(
        request,
        settings.google_redirect_uri,
    )


@router.get("/google/callback", name="google_callback")
async def google_callback(
    request: Request,
    database: Database = Depends(get_database),
) -> RedirectResponse:
    if not settings.google_client_id or not settings.google_client_secret:
        return _oauth_error_redirect("not_configured")
    if request.query_params.get("error"):
        return _oauth_error_redirect("provider_failed")

    try:
        token = await google_oauth.google.authorize_access_token(request)
    except OAuthError:
        return _oauth_error_redirect("provider_failed")

    profile = token.get("userinfo")
    if not isinstance(profile, dict):
        return _oauth_error_redirect("invalid_profile")
    try:
        user = _get_or_create_google_user(database, profile)
    except InvalidGoogleProfile:
        return _oauth_error_redirect("invalid_profile")
    except GoogleAccountConflict:
        return _oauth_error_redirect("account_conflict")
    if user.get("isActive", True) is not True:
        return _oauth_error_redirect("account_inactive")

    access_token = create_access_token(user)
    fragment = urlencode({"access_token": access_token})
    return RedirectResponse(
        f"{settings.frontend_url.rstrip('/')}/oauth/callback#{fragment}",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.get("/me")
def me(user: dict = Depends(get_current_user)) -> dict:
    return {"user": public_user(user)}
