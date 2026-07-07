from datetime import date, time, datetime
from pydantic import BaseModel, Field
from app.modules.appointments.models import AppointmentStatus, AppointmentSource, AppointmentSubjectType, QueueTokenStatus

class AppointmentBase(BaseModel):
    patient_id: int
    subject_type: AppointmentSubjectType = AppointmentSubjectType.SELF
    family_member_id: int | None = None
    appointment_date: date
    appointment_time: time
    duration_minutes: int = 15
    reason_for_visit: str | None = Field(None, max_length=255)

class AppointmentCreate(AppointmentBase):
    patient_id: int | None = None  # Optional for patient role bookings (derived from token)
    source: AppointmentSource = AppointmentSource.RECEPTIONIST

class AppointmentReschedule(BaseModel):
    appointment_date: date
    appointment_time: time
    duration_minutes: int | None = 15

class AppointmentCancelPayload(BaseModel):
    reason: str = Field(..., min_length=1, max_length=255)

class QueueTokenResponse(BaseModel):
    id: int
    appointment_id: int
    token_number: int
    queue_date: date
    status: QueueTokenStatus
    checked_in_at: datetime
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }

class AppointmentResponse(AppointmentBase):
    id: int
    status: AppointmentStatus
    source: AppointmentSource
    created_by_user_id: int | None = None
    created_at: datetime
    updated_at: datetime
    queue_token: QueueTokenResponse | None = None

    model_config = {
        "from_attributes": True
    }

class QueueTokenStatusUpdate(BaseModel):
    status: QueueTokenStatus
