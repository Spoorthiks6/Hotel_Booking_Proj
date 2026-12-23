from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongo import get_database
from app.database.serialization import public_user, serialize
from app.services.object_storage import serialize_many_with_image_urls
from app.services.ownership import accessible_hotels
from app.utils.auth import get_current_user

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/me")
def get_me(user: dict = Depends(get_current_user)) -> dict:
    return {"user": public_user(user)}


@router.get("/hotels")
def owned_hotels(
    user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> list[dict]:
    if user["role"] == "customer":
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail="Not authorized for this action")
    hotels = accessible_hotels(database, user)
    hotels.sort(
        key=lambda hotel: str(serialize(hotel.get("createdAt")) or ""),
        reverse=True,
    )
    return serialize_many_with_image_urls(hotels)
