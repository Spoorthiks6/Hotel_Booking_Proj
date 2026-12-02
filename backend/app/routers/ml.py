from datetime import datetime, time, timedelta, timezone
import math
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pymongo.database import Database

from app.database.mongo import get_database
from app.ml.features import (
    booking_features_from_documents,
    build_booking_features,
    guest_profile_rows,
)
from app.ml.inference import (
    predict_cancellation_probability,
    predict_guest_clusters,
    predict_price,
)
from app.ml.model_registry import MODEL_FILES, load_artifact
from app.schemas.ml import CancellationRiskRequest, PriceSuggestionRequest
from app.services.ownership import assert_owns_hotel
from app.services.pricing import calculate_dynamic_price, hotel_occupancy_for_night
from app.utils.auth import require_roles

router = APIRouter(prefix="/api/ml", tags=["machine learning"])


@router.get("/models")
def model_status(
    _user: dict = Depends(require_roles("staff", "admin")),
) -> dict[str, dict[str, bool]]:
    return {
        "models": {
            name: {"available": load_artifact(name) is not None}
            for name in MODEL_FILES
        }
    }


@router.post("/hotels/{hotel_id}/price-suggestion")
def suggest_room_price(
    hotel_id: str,
    payload: PriceSuggestionRequest,
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    hotel = assert_owns_hotel(database, hotel_id, user)
    if not ObjectId.is_valid(payload.roomId):
        raise HTTPException(status_code=404, detail="Room not found")
    room = database.rooms.find_one(
        {"_id": ObjectId(payload.roomId), "hotel": hotel["_id"]}
    )
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    try:
        base_price = float(room.get("basePrice", 0))
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Room base price is invalid") from exc
    if not math.isfinite(base_price) or base_price < 0:
        raise HTTPException(status_code=422, detail="Room base price is invalid")

    night = datetime.combine(payload.checkIn, time.min, tzinfo=timezone.utc)
    occupancy = hotel_occupancy_for_night(database, hotel["_id"], night)
    occupancy_pct = float(occupancy["occupancyPct"])
    fallback_price = calculate_dynamic_price(base_price, occupancy_pct)
    try:
        features = build_booking_features(
            room,
            hotel,
            payload.checkIn,
            payload.checkIn + timedelta(days=1),
            payload.leadTimeDays,
            adults=2,
            children=0,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Room pricing features are invalid") from exc

    artifact = load_artifact("regression")
    suggested_price = fallback_price
    source = "rule_based"
    fallback_reason = "model_missing"
    if artifact is not None:
        prediction = predict_price(features, artifact)
        if math.isfinite(prediction) and prediction >= 0:
            suggested_price = round(prediction, 2)
            source = "model"
            fallback_reason = None
        else:
            fallback_reason = "invalid_model_prediction"

    return {
        "hotelId": str(hotel["_id"]),
        "roomId": str(room["_id"]),
        "checkIn": payload.checkIn.isoformat(),
        "basePrice": round(base_price, 2),
        "occupancyPct": round(occupancy_pct, 1),
        "suggestedPrice": suggested_price,
        "currency": hotel.get("currency", "INR"),
        "source": source,
        "modelAvailable": source == "model",
        "fallbackReason": fallback_reason,
        "assumptions": {
            "adults": 2,
            "children": 0,
            "nights": 1,
            "leadTimeDays": payload.leadTimeDays,
        },
    }


@router.post("/hotels/{hotel_id}/cancellation-risk")
def cancellation_risks(
    hotel_id: str,
    payload: CancellationRiskRequest,
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    hotel = assert_owns_hotel(database, hotel_id, user)
    if any(not ObjectId.is_valid(booking_id) for booking_id in payload.bookingIds):
        raise HTTPException(status_code=404, detail="One or more bookings were not found")
    object_ids = list({ObjectId(booking_id) for booking_id in payload.bookingIds})
    bookings = list(
        database.bookings.find(
            {"_id": {"$in": object_ids}, "hotel": hotel["_id"]}
        )
    )
    if len(bookings) != len(object_ids):
        raise HTTPException(status_code=404, detail="One or more bookings were not found")

    artifact = load_artifact("cancellation")
    room_ids = {booking["room"] for booking in bookings}
    rooms = {
        room["_id"]: room
        for room in database.rooms.find({"_id": {"$in": list(room_ids)}})
    }
    results = []
    for booking in bookings:
        probability = None
        if artifact is not None and booking.get("status") == "confirmed":
            room = rooms.get(booking["room"])
            if room is None:
                raise HTTPException(status_code=422, detail="Booking room data is unavailable")
            try:
                features = booking_features_from_documents(booking, room, hotel)
            except (KeyError, TypeError, ValueError) as exc:
                raise HTTPException(
                    status_code=422,
                    detail="Booking prediction features are invalid",
                ) from exc
            probability = predict_cancellation_probability(features, artifact)
        results.append(
            {
                "bookingId": str(booking["_id"]),
                "cancellationProbability": probability,
                "modelAvailable": artifact is not None,
                "status": booking.get("status"),
            }
        )
    results_by_id = {result["bookingId"]: result for result in results}
    return {
        "modelAvailable": artifact is not None,
        "predictions": [
            results_by_id[booking_id]
            for booking_id in payload.bookingIds
            if booking_id in results_by_id
        ],
    }


@router.get("/hotels/{hotel_id}/guest-segments")
def guest_segments(
    hotel_id: str,
    user: dict = Depends(require_roles("staff", "admin")),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    hotel = assert_owns_hotel(database, hotel_id, user)
    try:
        profiles = guest_profile_rows(database.bookings.find({"hotel": hotel["_id"]}))
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Guest profile data is invalid") from exc
    artifact = load_artifact("guest_segmentation")
    if artifact is None:
        return {
            "modelAvailable": False,
            "segments": [],
            "fallbackReason": "model_missing",
        }
    if not profiles:
        return {"modelAvailable": True, "segments": []}

    labels = predict_guest_clusters(profiles, artifact)
    grouped: dict[int, list[dict[str, Any]]] = {}
    for profile, label in zip(profiles, labels):
        grouped.setdefault(label, []).append(profile)

    names = artifact.get("cluster_names", {})
    segments = []
    for label, guests in sorted(grouped.items()):
        guest_count = len(guests)
        segments.append(
            {
                "clusterId": label,
                "name": names.get(str(label), f"Cluster {label}"),
                "guestCount": guest_count,
                "meanBookingCount": round(
                    sum(guest["booking_count"] for guest in guests) / guest_count,
                    2,
                ),
                "meanAdr": round(sum(guest["mean_adr"] for guest in guests) / guest_count, 2),
                "meanLeadTimeDays": round(
                    sum(guest["mean_lead_time_days"] for guest in guests) / guest_count,
                    1,
                ),
                "meanNights": round(
                    sum(guest["mean_nights"] for guest in guests) / guest_count,
                    2,
                ),
                "cancellationRate": round(
                    sum(guest["cancellation_rate"] for guest in guests)
                    / guest_count
                    * 100,
                    1,
                ),
            }
        )
    return {
        "modelAvailable": True,
        "selectedK": artifact.get("selected_k"),
        "segments": segments,
    }
