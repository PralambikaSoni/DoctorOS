from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, field_validator
from app.modules.auth.models import UserRole

class StaffCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=150)
    role: UserRole
    password: str = Field(..., min_length=6)
    phone: str | None = Field(None, pattern=r"^\+?[0-9\s-]{10,20}$")

    @field_validator("role")
    @classmethod
    def validate_role(cls, value: UserRole) -> UserRole:
        if value == UserRole.PATIENT:
            raise ValueError("Cannot create patient users via this endpoint")
        return value

class StaffUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=150)
    phone: str | None = Field(None, pattern=r"^\+?[0-9\s-]{10,20}$")
    role: UserRole | None = None
    is_active: bool | None = None

    @field_validator("role")
    @classmethod
    def validate_role(cls, value: UserRole | None) -> UserRole | None:
        if value == UserRole.PATIENT:
            raise ValueError("Cannot assign patient role to staff members")
        return value

class ResetPasswordPayload(BaseModel):
    new_password: str = Field(..., min_length=6)

class UserResponse(BaseModel):
    id: int
    email: EmailStr
    role: UserRole
    full_name: str
    phone: str | None
    is_active: bool
    last_login_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }
