from datetime import datetime
from typing import TypedDict

from bson import ObjectId


class ReviewDocument(TypedDict, total=False):
    _id: ObjectId
    hotel: ObjectId
    customer: ObjectId
    booking: ObjectId
    rating: int
    comment: str
    createdAt: datetime
    updatedAt: datetime
