import json
import logging
from functools import lru_cache
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException

from app.config import settings
from app.database.serialization import serialize

logger = logging.getLogger(__name__)
IMAGE_URL_EXPIRY_SECONDS = 900
IMAGE_REFERENCE_PREFIX = "s3://"


@lru_cache(maxsize=4)
def _cached_client(region: str | None):
    return boto3.client("s3", region_name=region)


def _client():
    if not settings.s3_bucket:
        raise HTTPException(status_code=503, detail="S3 storage is not configured")
    return _cached_client(settings.aws_region or None)


def is_s3_reference(value: str) -> bool:
    return value.startswith(IMAGE_REFERENCE_PREFIX)


def s3_key(reference: str) -> str:
    if not is_s3_reference(reference):
        raise ValueError("Not an S3 image reference")
    key = reference[len(IMAGE_REFERENCE_PREFIX) :]
    if not key or any(part in {"", ".", ".."} for part in key.split("/")):
        raise ValueError("Invalid S3 object reference")
    return key


def validate_image_references(images: list[str], hotel_id: str | None) -> None:
    for image in images:
        if not is_s3_reference(image):
            continue
        if hotel_id is None:
            raise HTTPException(
                status_code=400,
                detail="S3 images can only be attached to an existing hotel",
            )
        try:
            key = s3_key(image)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid S3 image reference") from exc
        if not key.startswith(f"media/hotels/{hotel_id}/"):
            raise HTTPException(
                status_code=400,
                detail="S3 image does not belong to this hotel",
            )


def put_bytes(key: str, body: bytes, content_type: str) -> None:
    try:
        _client().put_object(
            Bucket=settings.s3_bucket,
            Key=key,
            Body=body,
            ContentType=content_type,
            ServerSideEncryption="AES256",
        )
    except (BotoCoreError, ClientError) as exc:
        logger.exception("S3 object upload failed")
        raise HTTPException(status_code=502, detail="S3 object upload failed") from exc


def put_json(key: str, document: dict[str, Any]) -> None:
    body = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    put_bytes(key, body, "application/json")


def get_json(key: str) -> dict[str, Any]:
    try:
        response = _client().get_object(Bucket=settings.s3_bucket, Key=key)
        body = response["Body"]
        try:
            return json.loads(body.read().decode("utf-8"))
        finally:
            body.close()
    except (BotoCoreError, ClientError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        logger.exception("S3 object read failed")
        raise HTTPException(status_code=502, detail="S3 object read failed") from exc


def image_url(reference: str) -> str:
    if not is_s3_reference(reference):
        return reference
    try:
        return _client().generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.s3_bucket, "Key": s3_key(reference)},
            ExpiresIn=IMAGE_URL_EXPIRY_SECONDS,
        )
    except (BotoCoreError, ClientError, ValueError) as exc:
        logger.exception("S3 image URL generation failed")
        raise HTTPException(status_code=502, detail="S3 image URL generation failed") from exc


def serialize_with_image_urls(document: dict[str, Any]) -> dict[str, Any]:
    result = serialize(document)
    images = document.get("images") or []
    if any(is_s3_reference(image) for image in images):
        result["imageUrls"] = [
            image_url(image) if is_s3_reference(image) else None
            for image in images
        ]
    return result


def serialize_many_with_image_urls(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [serialize_with_image_urls(document) for document in documents]
