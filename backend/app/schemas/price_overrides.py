from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PriceOverrideCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hotelId: str
    roomId: str | None = None
    startDate: str
    endDate: str
    adjustmentType: Literal["percentage", "fixed"]
    value: float = Field(ge=0, allow_inf_nan=False)
    reason: str = Field(default="", max_length=500)
