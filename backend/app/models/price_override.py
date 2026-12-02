from datetime import datetime
from typing import Literal, TypedDict

from bson import ObjectId


class PriceOverrideDocument(TypedDict, total=False):
    _id: ObjectId
    hotel: ObjectId
    room: ObjectId | None
    startDate: datetime
    endDate: datetime
    adjustmentType: Literal["percentage", "fixed"]
    value: float
    reason: str
    createdBy: ObjectId
    createdAt: datetime
    updatedAt: datetime
