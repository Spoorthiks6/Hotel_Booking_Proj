from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class PriceSuggestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    roomId: str
    checkIn: date
    leadTimeDays: int = Field(default=30, ge=0, le=3650)


class CancellationRiskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bookingIds: list[str] = Field(min_length=1, max_length=100)
