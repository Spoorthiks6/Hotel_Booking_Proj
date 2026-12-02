from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from typing_extensions import Annotated

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class LocationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: ShortText
    country: ShortText
    address: str = Field(default="", max_length=300)


class HotelCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ShortText
    description: str = Field(default="", max_length=10000)
    location: LocationInput
    amenities: list[str] = Field(default_factory=list, max_length=100)
    images: list[str] = Field(default_factory=list, max_length=30)


class HotelUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ShortText | None = None
    description: str | None = Field(default=None, max_length=10000)
    location: LocationInput | None = None
    amenities: list[str] | None = Field(default=None, max_length=100)
    images: list[str] | None = Field(default=None, max_length=30)


class HotelSearchResponse(BaseModel):
    total: int
    page: int
    limit: int
    hotels: list[dict[str, Any]]
