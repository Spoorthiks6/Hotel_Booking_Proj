from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from typing_extensions import Annotated

RoomNumber = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
RoomType = Literal["single", "double", "deluxe", "suite"]


class RoomCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    roomNumber: RoomNumber
    type: RoomType = "double"
    basePrice: float = Field(ge=0, allow_inf_nan=False)
    capacity: int = Field(default=2, ge=1, le=20)
    images: list[str] = Field(default_factory=list, max_length=30)


class RoomUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    roomNumber: RoomNumber | None = None
    type: RoomType | None = None
    capacity: int | None = Field(default=None, ge=1, le=20)
    images: list[str] | None = Field(default=None, max_length=30)


class RoomPriceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    basePrice: float = Field(ge=0, allow_inf_nan=False)


class RoomBlockUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    isBlocked: bool
    blockReason: str = Field(default="", max_length=500)
