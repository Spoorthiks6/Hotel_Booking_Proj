from pydantic import BaseModel, ConfigDict, Field


class ReviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bookingId: str
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=2000)
