from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel

class AppointmentSummaryResponse(BaseModel):
    summary: dict[str, int]

class RevenueSummaryResponse(BaseModel):
    total_billed: Decimal
    total_collected: Decimal
    outstanding_balance: Decimal

class ClinicalMedicineItem(BaseModel):
    name: str
    form: str
    dosage: str
    duration_days: int | None = None

class ClinicalVisitHistoryItem(BaseModel):
    consultation_id: int
    visit_date: date
    chief_complaint: str | None = None
    vitals_bp: str | None = None
    vitals_temperature: str | None = None
    vitals_weight: str | None = None
    vitals_height: str | None = None
    clinical_notes: str | None = None
    primary_diagnosis: str | None = None
    other_diagnoses: list[str] = []
    medicines: list[ClinicalMedicineItem] = []
    lab_recommendations: list[str] = []
    radiology_recommendations: list[str] = []

class PatientVisitHistoryResponse(BaseModel):
    patient_id: int
    patient_name: str
    blood_group: str | None = None
    known_allergies: str | None = None
    visits: list[ClinicalVisitHistoryItem] = []
