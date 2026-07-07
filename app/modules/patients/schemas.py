from datetime import date, datetime
from pydantic import BaseModel, EmailStr, Field
from app.modules.patients.models import PatientGender, DocumentCategory

# Patient schemas
class PatientBase(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    date_of_birth: date | None = None
    gender: PatientGender = PatientGender.UNSPECIFIED
    phone: str = Field(..., pattern=r"^\+?[0-9\s-]{10,20}$")
    email: EmailStr | None = None
    address: str | None = None
    blood_group: str | None = Field(None, max_length=5)
    height_cm: str | None = Field(None, max_length=10)
    weight_kg: str | None = Field(None, max_length=10)
    emergency_contact_name: str | None = Field(None, max_length=150)
    emergency_contact_phone: str | None = Field(None, pattern=r"^\+?[0-9\s-]{10,20}$")
    known_allergies: str | None = None

class PatientCreate(PatientBase):
    pass

class PatientUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=150)
    date_of_birth: date | None = None
    gender: PatientGender | None = None
    phone: str | None = Field(None, pattern=r"^\+?[0-9\s-]{10,20}$")
    email: EmailStr | None = None
    address: str | None = None
    blood_group: str | None = Field(None, max_length=5)
    height_cm: str | None = Field(None, max_length=10)
    weight_kg: str | None = Field(None, max_length=10)
    emergency_contact_name: str | None = Field(None, max_length=150)
    emergency_contact_phone: str | None = Field(None, pattern=r"^\+?[0-9\s-]{10,20}$")
    known_allergies: str | None = None

class PatientResponse(PatientBase):
    id: int
    user_id: int | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }

# FamilyMember schemas
class FamilyMemberBase(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    date_of_birth: date | None = None
    gender: PatientGender = PatientGender.UNSPECIFIED
    relationship: str = Field(..., min_length=1, max_length=50)
    known_allergies: str | None = None

class FamilyMemberCreate(FamilyMemberBase):
    pass

class FamilyMemberUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=150)
    date_of_birth: date | None = None
    gender: PatientGender | None = None
    relationship: str | None = Field(None, min_length=1, max_length=50)
    known_allergies: str | None = None

class FamilyMemberResponse(FamilyMemberBase):
    id: int
    primary_patient_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }

# Document schemas
class DocumentResponse(BaseModel):
    id: int
    patient_id: int
    uploaded_by_user_id: int | None = None
    file_name: str
    file_path: str
    file_type: str | None = None
    category: DocumentCategory
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }

class PatientListResponse(BaseModel):
    items: list[PatientResponse]
    total: int
    page: int
    page_size: int
