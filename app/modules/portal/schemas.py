from datetime import date
from pydantic import BaseModel, Field, EmailStr
from app.modules.appointments.schemas import AppointmentResponse
from app.modules.prescriptions.schemas import PrescriptionResponse
from app.modules.billing.schemas import InvoiceResponse
from app.modules.patients.models import PatientGender

class PortalDashboardResponse(BaseModel):
    next_appointment: AppointmentResponse | None = None
    latest_prescription: PrescriptionResponse | None = None
    pending_invoice: InvoiceResponse | None = None

class PortalProfileUpdate(BaseModel):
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
