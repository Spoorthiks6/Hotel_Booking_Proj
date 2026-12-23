from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.auth import Name, Password


class StaffCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    email: EmailStr
    password: Password
    hotelIds: list[str] = Field(default_factory=list)


class AdminCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    email: EmailStr
    password: Password


class RoleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["customer", "staff", "admin", "head_admin"]


class AllHotelsAccessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
