from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.database.mongo import get_database
from app.database.serialization import serialize
from app.schemas.access import (
    AdminCreateRequest,
    AllHotelsAccessRequest,
    RoleUpdateRequest,
    StaffCreateRequest,
)
from app.services.ownership import accessible_hotel_ids
from app.utils.auth import hash_password, require_roles

router = APIRouter(prefix="/api/access", tags=["staff access"])


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _user(database: Database, user_id: str) -> dict[str, Any]:
    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=404, detail="User not found")
    user = database.users.find_one({"_id": ObjectId(user_id)})
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def _audit(
    database: Database,
    actor: dict[str, Any],
    subject: dict[str, Any],
    action: str,
    changes: dict[str, Any],
) -> None:
    database["access_audit"].insert_one(
        {
            "actorUserId": actor["_id"],
            "subjectUserId": subject["_id"],
            "action": action,
            "changes": changes,
            "createdAt": _now(),
        }
    )


def _access_record(database: Database, user: dict[str, Any]) -> dict[str, Any]:
    hotel_ids = accessible_hotel_ids(database, user)
    hotels = list(
        database.hotels.find(
            {"_id": {"$in": hotel_ids}},
            {"name": 1, "location": 1},
        )
    ) if hotel_ids else []
    hotels.sort(key=lambda hotel: hotel.get("name", "").casefold())
    return {
        "id": str(user["_id"]),
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "isActive": user.get("isActive", True) is True,
        "allHotelsAccess": user.get("allHotelsAccess", False) is True,
        "hotels": [
            {
                "id": str(hotel["_id"]),
                "name": hotel.get("name", "Unnamed hotel"),
                "city": (hotel.get("location") or {}).get("city"),
            }
            for hotel in hotels
        ],
    }


def _validate_hotels(database: Database, hotel_ids: list[str]) -> list[ObjectId]:
    if any(not ObjectId.is_valid(hotel_id) for hotel_id in hotel_ids):
        raise HTTPException(status_code=404, detail="One or more hotels were not found")
    object_ids = list(dict.fromkeys(ObjectId(hotel_id) for hotel_id in hotel_ids))
    found = {hotel["_id"] for hotel in database.hotels.find({"_id": {"$in": object_ids}}, {"_id": 1})}
    if found != set(object_ids):
        raise HTTPException(status_code=404, detail="One or more hotels were not found")
    return object_ids


def _create_user(
    database: Database,
    actor: dict[str, Any],
    payload: StaffCreateRequest | AdminCreateRequest,
    role: str,
    hotel_ids: list[str] | None = None,
) -> dict[str, Any]:
    email = str(payload.email).strip().lower()
    now = _now()
    user = {
        "name": payload.name,
        "email": email,
        "passwordHash": hash_password(payload.password),
        "role": role,
        "hotel": None,
        "allHotelsAccess": False,
        "isActive": True,
        "createdAt": now,
        "updatedAt": now,
    }
    object_ids = _validate_hotels(database, hotel_ids or [])
    try:
        result = database.users.insert_one(user)
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=409, detail="Email already registered") from exc
    user["_id"] = result.inserted_id
    for hotel_id in object_ids:
        database["staff_hotel_assignments"].insert_one(
            {
                "staffUserId": user["_id"],
                "hotelId": hotel_id,
                "assignedByUserId": actor["_id"],
                "source": "admin_assignment",
                "createdAt": now,
                "isActive": True,
            }
        )
    if object_ids:
        user["hotel"] = object_ids[0]
        database.users.update_one({"_id": user["_id"]}, {"$set": {"hotel": object_ids[0]}})
    _audit(database, actor, user, "user_created", {"role": role, "hotelIds": [str(i) for i in object_ids]})
    return _access_record(database, user)


@router.get("/staff")
def list_staff(
    actor: dict[str, Any] = Depends(require_roles("admin")),
    database: Database = Depends(get_database),
) -> list[dict[str, Any]]:
    roles = ["staff", "admin", "head_admin"] if actor["role"] == "head_admin" else ["staff"]
    users = database.users.find({"role": {"$in": roles}}).sort("createdAt", -1)
    return [_access_record(database, user) for user in users]


@router.post("/staff", status_code=status.HTTP_201_CREATED)
def create_staff(
    payload: StaffCreateRequest,
    actor: dict[str, Any] = Depends(require_roles("admin")),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    return _create_user(database, actor, payload, "staff", payload.hotelIds)


@router.post("/admins", status_code=status.HTTP_201_CREATED)
def create_admin(
    payload: AdminCreateRequest,
    actor: dict[str, Any] = Depends(require_roles("head_admin")),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    return _create_user(database, actor, payload, "admin")


@router.patch("/users/{user_id}/role")
def change_role(
    user_id: str,
    payload: RoleUpdateRequest,
    actor: dict[str, Any] = Depends(require_roles("head_admin")),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    target = _user(database, user_id)
    if target["_id"] == actor["_id"]:
        raise HTTPException(status_code=403, detail="You cannot change your own role")
    if target["role"] == "head_admin" and target.get("isActive", True) and payload.role != "head_admin":
        active_heads = database.users.count_documents(
            {"role": "head_admin", "isActive": {"$ne": False}}
        )
        if active_heads <= 1:
            raise HTTPException(status_code=409, detail="The last active head admin cannot be removed")

    changes = {"role": {"from": target["role"], "to": payload.role}}
    updates: dict[str, Any] = {"role": payload.role, "updatedAt": _now()}
    if payload.role != "staff":
        updates["allHotelsAccess"] = False
    database.users.update_one({"_id": target["_id"]}, {"$set": updates})
    target.update(updates)
    _audit(database, actor, target, "role_changed", changes)
    return _access_record(database, target)


@router.put("/staff/{user_id}/hotels/{hotel_id}")
def assign_hotel(
    user_id: str,
    hotel_id: str,
    actor: dict[str, Any] = Depends(require_roles("admin")),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    target = _user(database, user_id)
    if target["role"] != "staff":
        raise HTTPException(status_code=403, detail="Hotels can only be assigned to staff")
    hotel_ids = _validate_hotels(database, [hotel_id])
    hotel_oid = hotel_ids[0]
    assignment_filter = {"staffUserId": target["_id"], "hotelId": hotel_oid}
    existing_assignment = database["staff_hotel_assignments"].find_one(assignment_filter)
    if existing_assignment and existing_assignment.get("isActive", True) is True:
        raise HTTPException(status_code=409, detail="Staff member is already assigned to this hotel")
    now = _now()
    database["staff_hotel_assignments"].update_one(
        assignment_filter,
        {
            "$set": {
                "assignedByUserId": actor["_id"],
                "source": "admin_assignment",
                "createdAt": now,
                "isActive": True,
            },
            "$unset": {"revokedAt": "", "revokedByUserId": ""},
        },
        upsert=True,
    )
    if not target.get("hotel"):
        database.users.update_one({"_id": target["_id"]}, {"$set": {"hotel": hotel_oid}})
        target["hotel"] = hotel_oid
    _audit(database, actor, target, "hotel_assigned", {"hotelId": str(hotel_oid)})
    return _access_record(database, target)


@router.delete("/staff/{user_id}/hotels/{hotel_id}")
def remove_hotel_assignment(
    user_id: str,
    hotel_id: str,
    actor: dict[str, Any] = Depends(require_roles("admin")),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    target = _user(database, user_id)
    if target["role"] != "staff":
        raise HTTPException(status_code=403, detail="Hotel assignments only apply to staff")
    hotel_ids = _validate_hotels(database, [hotel_id])
    hotel_oid = hotel_ids[0]
    result = database["staff_hotel_assignments"].update_one(
        {
            "staffUserId": target["_id"],
            "hotelId": hotel_oid,
            "isActive": {"$ne": False},
        },
        {
            "$set": {
                "isActive": False,
                "revokedAt": _now(),
                "revokedByUserId": actor["_id"],
            }
        },
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Hotel assignment not found")
    if target.get("hotel") == hotel_oid:
        remaining_ids = accessible_hotel_ids(database, target)
        database.users.update_one(
            {"_id": target["_id"]},
            {"$set": {"hotel": remaining_ids[0] if remaining_ids else None}},
        )
        target["hotel"] = remaining_ids[0] if remaining_ids else None
    _audit(database, actor, target, "hotel_assignment_removed", {"hotelId": str(hotel_oid)})
    return _access_record(database, target)


@router.patch("/users/{user_id}/all-hotels")
def set_all_hotels_access(
    user_id: str,
    payload: AllHotelsAccessRequest,
    actor: dict[str, Any] = Depends(require_roles("head_admin")),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    target = _user(database, user_id)
    if target["role"] != "staff":
        raise HTTPException(status_code=403, detail="All-hotels access can only be granted to staff")
    previous = target.get("allHotelsAccess", False) is True
    database.users.update_one(
        {"_id": target["_id"]},
        {"$set": {"allHotelsAccess": payload.enabled, "updatedAt": _now()}},
    )
    target["allHotelsAccess"] = payload.enabled
    _audit(
        database,
        actor,
        target,
        "all_hotels_access_changed",
        {"from": previous, "to": payload.enabled},
    )
    return _access_record(database, target)


@router.post("/users/{user_id}/deactivate")
def deactivate_user(
    user_id: str,
    actor: dict[str, Any] = Depends(require_roles("admin")),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    target = _user(database, user_id)
    if actor["role"] != "head_admin" and target["role"] != "staff":
        raise HTTPException(status_code=403, detail="Only a head admin can deactivate non-staff accounts")
    if target["role"] == "head_admin" and target.get("isActive", True):
        active_heads = database.users.count_documents(
            {"role": "head_admin", "isActive": {"$ne": False}}
        )
        if active_heads <= 1:
            raise HTTPException(status_code=409, detail="The last active head admin cannot be deactivated")
    if target.get("isActive", True) is False:
        raise HTTPException(status_code=409, detail="Account is already inactive")
    database.users.update_one(
        {"_id": target["_id"]},
        {"$set": {"isActive": False, "updatedAt": _now()}},
    )
    target["isActive"] = False
    _audit(database, actor, target, "user_deactivated", {"isActive": {"from": True, "to": False}})
    return _access_record(database, target)


@router.get("/audit")
def list_access_audit(
    _actor: dict[str, Any] = Depends(require_roles("admin")),
    limit: int = Query(default=100, ge=1, le=200),
    database: Database = Depends(get_database),
) -> list[dict[str, Any]]:
    entries = database["access_audit"].find({}).sort("createdAt", -1).limit(limit)
    return serialize(list(entries))
