from datetime import datetime
from pydantic import BaseModel, Field
from app.modules.consultations.models import ConsultationStatus, RecommendationStatus, MedicalHistoryCategory, VisitTimelineEventType

# Diagnosis schemas
class DiagnosisCreate(BaseModel):
    diagnosis_text: str = Field(..., min_length=1, max_length=255)
    icd_code: str | None = Field(None, max_length=20)
    is_primary: bool = False

class DiagnosisResponse(DiagnosisCreate):
    id: int
    consultation_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }

# Recommendation schemas
class LabTestCreate(BaseModel):
    test_name: str = Field(..., min_length=1, max_length=150)
    notes: str | None = Field(None, max_length=255)

class LabTestResponse(LabTestCreate):
    id: int
    consultation_id: int
    status: RecommendationStatus
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }

class RadiologyCreate(BaseModel):
    study_name: str = Field(..., min_length=1, max_length=150)
    notes: str | None = Field(None, max_length=255)

class RadiologyResponse(RadiologyCreate):
    id: int
    consultation_id: int
    status: RecommendationStatus
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }

# Medical History schemas
class MedicalHistoryCreate(BaseModel):
    condition: str = Field(..., min_length=1, max_length=255)
    category: MedicalHistoryCategory
    notes: str | None = None

class MedicalHistoryResponse(MedicalHistoryCreate):
    id: int
    patient_id: int
    recorded_by_user_id: int | None = None
    recorded_at: datetime

    model_config = {
        "from_attributes": True
    }

# Timeline schemas
class VisitTimelineEventResponse(BaseModel):
    id: int
    patient_id: int
    event_type: VisitTimelineEventType
    reference_id: int
    event_date: datetime
    summary: str

    model_config = {
        "from_attributes": True
    }

# Consultation schemas
class ConsultationCreate(BaseModel):
    appointment_id: int

class ConsultationUpdate(BaseModel):
    chief_complaint: str | None = None
    vitals_bp: str | None = Field(None, max_length=20)
    vitals_pulse: str | None = Field(None, max_length=10)
    vitals_temperature: str | None = Field(None, max_length=10)
    vitals_weight: str | None = Field(None, max_length=10)
    vitals_height: str | None = Field(None, max_length=10)
    clinical_notes: str | None = None

class ConsultationResponse(BaseModel):
    id: int
    appointment_id: int
    doctor_user_id: int | None = None
    started_at: datetime
    completed_at: datetime | None = None
    status: ConsultationStatus
    
    # Clinical details
    chief_complaint: str | None = None
    vitals_bp: str | None = None
    vitals_pulse: str | None = None
    vitals_temperature: str | None = None
    vitals_weight: str | None = None
    vitals_height: str | None = None
    clinical_notes: str | None = None
    
    # Patient demographics/history pre-fetched in response headers/summary
    patient_blood_group: str | None = None
    patient_known_allergies: str | None = None
    
    # Nested clinical components
    diagnoses: list[DiagnosisResponse] = []
    lab_recommendations: list[LabTestResponse] = []
    radiology_recommendations: list[RadiologyResponse] = []

    model_config = {
        "from_attributes": True
    }

class ConsultationReceptionistResponse(BaseModel):
    id: int
    appointment_id: int
    doctor_user_id: int | None = None
    started_at: datetime
    completed_at: datetime | None = None
    status: ConsultationStatus

    model_config = {
        "from_attributes": True
    }
