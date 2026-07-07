from datetime import datetime
from pydantic import BaseModel, Field
from app.modules.prescriptions.models import MedicineForm

# Medicine schemas
class MedicineCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    generic_name: str | None = Field(None, max_length=150)
    form: MedicineForm = MedicineForm.TABLET
    strength: str | None = Field(None, max_length=50)

class MedicineResponse(MedicineCreate):
    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }

# PrescriptionItem schemas
class PrescriptionItemCreate(BaseModel):
    medicine_id: int
    dosage: str = Field(..., min_length=1, max_length=50)  # e.g., "1-0-1"
    frequency: str | None = Field(None, max_length=50)     # e.g., "After food"
    duration_days: int | None = Field(None, ge=1)
    special_instructions: str | None = Field(None, max_length=255)

class PrescriptionItemResponse(PrescriptionItemCreate):
    id: int
    prescription_id: int
    medicine: MedicineResponse
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }

# Prescription schemas
class PrescriptionCreate(BaseModel):
    consultation_id: int
    advice: str | None = None
    items: list[PrescriptionItemCreate] = []

class PrescriptionUpdate(BaseModel):
    advice: str | None = None

class PrescriptionResponse(BaseModel):
    id: int
    consultation_id: int
    issued_at: datetime
    advice: str | None = None
    is_locked: bool
    pdf_path: str | None = None
    items: list[PrescriptionItemResponse] = []
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }
