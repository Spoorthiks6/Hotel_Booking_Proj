from datetime import datetime
from typing import Literal, TypedDict

from bson import ObjectId


class UserDocument(TypedDict, total=False):
    _id: ObjectId
    name: str
    email: str
    passwordHash: str
    role: Literal["customer", "staff", "admin"]
    hotel: ObjectId | None
    createdAt: datetime
    updatedAt: datetime


class HotelDocument(TypedDict, total=False):
    _id: ObjectId
    name: str
    description: str
    location: dict[str, str]
    amenities: list[str]
    images: list[str]
    owner: ObjectId
    avgRating: float
    reviewCount: int
    createdAt: datetime
    updatedAt: datetime


class RoomDocument(TypedDict, total=False):
    _id: ObjectId
    hotel: ObjectId
    roomNumber: str
    type: Literal["single", "double", "deluxe", "suite"]
    basePrice: float
    capacity: int
    isBlocked: bool
    blockReason: str
    images: list[str]
    createdAt: datetime
    updatedAt: datetime


class BookingDocument(TypedDict, total=False):
    _id: ObjectId
    room: ObjectId
    hotel: ObjectId
    customer: ObjectId
    checkIn: datetime
    checkOut: datetime
    nights: int
    adults: int
    children: int
    basePrice: float
    pricePerNight: float
    nightlyPrices: list[float]
    totalPrice: float
    status: Literal["confirmed", "cancelled", "completed"]
    cancelledAt: datetime | None
    createdAt: datetime
    updatedAt: datetime


class RoomDateLockDocument(TypedDict, total=False):
    _id: ObjectId
    room: ObjectId
    date: datetime
    booking: ObjectId
