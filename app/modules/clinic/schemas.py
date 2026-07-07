from datetime import time, datetime
from decimal import Decimal
from pydantic import BaseModel, EmailStr, Field

class ClinicBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    address: str | None = None
    phone: str | None = Field(None, pattern=r"^\+?[0-9\s-]{10,20}$")
    email: EmailStr | None = None
    opening_time: time | None = None
    closing_time: time | None = None
    consultation_fee_default: Decimal = Field(default=Decimal("0.00"), ge=0)
    timezone: str = "Asia/Kolkata"

class ClinicUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=200)
    address: str | None = None
    phone: str | None = Field(None, pattern=r"^\+?[0-9\s-]{10,20}$")
    email: EmailStr | None = None
    opening_time: time | None = None
    closing_time: time | None = None
    consultation_fee_default: Decimal | None = Field(None, ge=0)
    timezone: str | None = None

class ClinicResponse(ClinicBase):
    id: int
    logo_path: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }

class DoctorProfileBase(BaseModel):
    qualification: str | None = Field(None, max_length=255)
    specialization: str | None = Field(None, max_length=150)
    registration_number: str | None = Field(None, max_length=100)
    bio: str | None = None
    years_of_experience: int | None = Field(None, ge=0)

class DoctorProfileUpdate(DoctorProfileBase):
    pass

class DoctorProfileResponse(DoctorProfileBase):
    id: int
    user_id: int
    signature_image_path: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }
