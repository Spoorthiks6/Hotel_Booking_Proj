from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=4000)
    hotelId: str | None = None
    roomId: str | None = None
    city: str | None = None
    checkIn: date | None = None
    checkOut: date | None = None


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hotelId: str
    fromDate: date
    toDate: date


class HotelDescriptionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hotelId: str
    tone: Literal["professional", "friendly", "luxury"] = "professional"
    highlights: list[str] = Field(default_factory=list, max_length=20)


class ReviewReplyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hotelId: str
    reviewId: str
    tone: Literal["professional", "friendly", "apologetic"] = "professional"


class GuestSummaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hotelId: str
