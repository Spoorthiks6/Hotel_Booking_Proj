from datetime import datetime, timezone
from typing import Any

from bson import ObjectId


def serialize(value: Any) -> Any:
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    if isinstance(value, dict):
        return {
            ("_id" if key == "_id" else key): serialize(item)
            for key, item in value.items()
            if key not in {"password", "passwordHash"}
        }
    if isinstance(value, list):
        return [serialize(item) for item in value]
    return value


def public_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(user["_id"]),
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "hotel": str(user["hotel"]) if user.get("hotel") else None,
        "allHotelsAccess": bool(user.get("allHotelsAccess", False)),
        "isActive": user.get("isActive", True) is True,
    }


def serialize_document(document: dict[str, Any] | None) -> dict[str, Any] | None:
    return serialize(document) if document is not None else None
