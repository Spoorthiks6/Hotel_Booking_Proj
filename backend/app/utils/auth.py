from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.database import Database

from app.config import settings
from app.database.mongo import get_database

bearer_scheme = HTTPBearer(auto_error=False)
ROLES = {"customer", "staff", "admin", "head_admin"}
ROLE_ACCESS = {
    "customer": {"customer"},
    "staff": {"staff", "admin", "head_admin"},
    "admin": {"admin", "head_admin"},
    "head_admin": {"head_admin"},
}


def hash_password(password: str) -> str:
    if len(password.encode("utf-8")) > 72:
        raise HTTPException(status_code=400, detail="Password must be at most 72 UTF-8 bytes")
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except (ValueError, TypeError):
        return False


def create_access_token(user: dict[str, Any]) -> str:
    if not settings.jwt_secret:
        raise RuntimeError("JWT_SECRET must be configured")
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user["_id"]),
            "role": user["role"],
            "iat": now,
            "exp": now + timedelta(minutes=settings.jwt_expiry_minutes),
        },
        settings.jwt_secret,
        algorithm="HS256",
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        if not settings.jwt_secret:
            raise RuntimeError("JWT_SECRET must be configured")
        payload = jwt.decode(credentials.credentials, settings.jwt_secret, algorithms=["HS256"])
        subject = payload.get("sub") or payload.get("id")
        if not isinstance(subject, str):
            raise jwt.InvalidTokenError("Missing subject")
    except (jwt.InvalidTokenError, RuntimeError) as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc

    from bson import ObjectId
    if not ObjectId.is_valid(subject):
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user = database.users.find_one({"_id": ObjectId(subject)})
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    if user.get("isActive", True) is not True:
        raise HTTPException(status_code=401, detail="Account is inactive")
    return user


def require_roles(*roles: str):
    invalid = set(roles) - ROLES
    if invalid:
        raise ValueError(f"Unknown role(s): {', '.join(sorted(invalid))}")

    def role_dependency(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        allowed_roles = set().union(*(ROLE_ACCESS[role] for role in roles))
        if user["role"] not in allowed_roles:
            raise HTTPException(status_code=403, detail="Not authorized for this action")
        return user

    return role_dependency
