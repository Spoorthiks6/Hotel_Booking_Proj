from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from bson import ObjectId
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pymongo.database import Database
from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.database.mongo import get_database
from app.services.object_storage import (
    IMAGE_REFERENCE_PREFIX,
    image_url,
    put_bytes,
)
from app.services.ownership import assert_owns_hotel
from app.utils.auth import require_roles

router = APIRouter(prefix="/api/media", tags=["media"])
MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
IMAGE_SIGNATURES = {
    "image/jpeg": lambda body: body.startswith(b"\xff\xd8\xff"),
    "image/png": lambda body: body.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/webp": lambda body: len(body) >= 12 and body[:4] == b"RIFF" and body[8:12] == b"WEBP",
}


@router.post("/images", status_code=status.HTTP_201_CREATED)
async def upload_image(
    hotelId: str = Form(...),
    scope: Literal["hotel", "room"] = Form(default="hotel"),
    roomId: str | None = Form(default=None),
    file: UploadFile = File(...),
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> dict:
    hotel = assert_owns_hotel(database, hotelId, user)
    content_type = file.content_type
    if not isinstance(content_type, str) or content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Only JPEG, PNG, and WebP images are accepted",
        )
    if scope == "hotel" and roomId:
        raise HTTPException(status_code=400, detail="Hotel image uploads cannot include roomId")

    room = None
    if roomId:
        if scope != "room" or not ObjectId.is_valid(roomId):
            raise HTTPException(status_code=400, detail="Invalid room image target")
        room = database.rooms.find_one(
            {"_id": ObjectId(roomId), "hotel": hotel["_id"]},
        )
        if room is None:
            raise HTTPException(status_code=404, detail="Room not found")

    current_images = (room or hotel).get("images") or []
    if room is not None or scope == "hotel":
        if len(current_images) >= 30:
            raise HTTPException(status_code=400, detail="Image limit reached")

    body = await file.read(MAX_IMAGE_BYTES + 1)
    if len(body) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds the 5 MB limit")
    if not IMAGE_SIGNATURES[content_type](body):
        raise HTTPException(status_code=400, detail="Image contents do not match the declared type")

    extension = ALLOWED_IMAGE_TYPES[content_type]
    key = f"media/hotels/{hotel['_id']}/{uuid4().hex}{extension}"
    reference = f"{IMAGE_REFERENCE_PREFIX}{key}"
    url = await run_in_threadpool(image_url, reference)
    await run_in_threadpool(put_bytes, key, body, content_type)

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if scope == "hotel":
        database.hotels.update_one(
            {"_id": hotel["_id"]},
            {"$push": {"images": reference}, "$set": {"updatedAt": now}},
        )
    elif room is not None:
        database.rooms.update_one(
            {"_id": room["_id"]},
            {"$push": {"images": reference}, "$set": {"updatedAt": now}},
        )

    return {"image": reference, "url": url, "attached": scope == "hotel" or room is not None}


@router.get("/status")
def media_status() -> dict[str, bool]:
    return {"s3Enabled": bool(settings.s3_bucket)}
