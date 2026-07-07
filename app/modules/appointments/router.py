from datetime import date
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.appointments import services
from app.modules.appointments.models import AppointmentStatus
from app.modules.appointments.schemas import (
    AppointmentCreate, AppointmentReschedule, AppointmentCancelPayload,
    AppointmentResponse, QueueTokenResponse, QueueTokenStatusUpdate
)

router = APIRouter(tags=["Appointments & Queue"])

@router.get("/appointments", response_model=list[AppointmentResponse])
def get_staff_appointments(
    appt_date: date | None = Query(None, alias="date", description="Filter appointments by date"),
    status: AppointmentStatus | None = Query(None, description="Filter appointments by status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor", "receptionist"))
):
    """Retrieves all clinic bookings. Accessible by doctor or receptionist."""
    return services.list_appointments(db, acting_user=current_user, appt_date=appt_date, status=status)

@router.get("/appointments/me", response_model=list[AppointmentResponse])
def get_patient_appointments(
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("patient"))
):
    """Retrieves all bookings made by the logged-in patient and their dependents."""
    return services.list_patient_appointments(db, patient_user_id=current_user.id)

@router.get("/appointments/available-slots", response_model=list[str])
def get_available_appointment_slots(
    appt_date: date = Query(..., alias="date", description="Date to retrieve open slots for"),
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Retrieves 15-minute slot openings based on operating hours and bookings."""
    return services.get_available_slots(db, check_date=appt_date)

@router.get("/appointments/{id}", response_model=AppointmentResponse)
def get_appointment_details(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Retrieves full details of a booking. Owner or staff access checked."""
    return services.get_appointment_by_id(db, acting_user=current_user, appt_id=id)

@router.post("/appointments", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
def create_appointment(
    payload: AppointmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Schedules a new clinical appointment. Validates overlap and operational hours."""
    return services.book_appointment(db, acting_user=current_user, schema=payload)

@router.put("/appointments/{id}/reschedule", response_model=AppointmentResponse)
def reschedule_appointment(
    id: int,
    payload: AppointmentReschedule,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Modifies the date or time of an existing booking. Re-runs overlap validation."""
    return services.reschedule_appointment(db, acting_user=current_user, appt_id=id, schema=payload)

@router.put("/appointments/{id}/cancel", response_model=AppointmentResponse)
def cancel_appointment(
    id: int,
    payload: AppointmentCancelPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Cancels a scheduled booking."""
    return services.cancel_appointment(db, acting_user=current_user, appt_id=id, reason=payload.reason)

@router.put("/appointments/{id}/check-in", response_model=QueueTokenResponse)
def check_in_patient(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("receptionist"))
):
    """Receptionist checks in a patient, generating their live daily token."""
    return services.check_in_patient(db, staff_id=current_user.id, appt_id=id)

# ----------------- Queue Management -----------------

@router.get("/queue/today", response_model=list[QueueTokenResponse])
def get_today_queue(
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor", "receptionist"))
):
    """Retrieves all Checked-In patient tokens for today. Staff only."""
    return services.get_today_queue(db)

@router.put("/queue/{token_id}/status", response_model=QueueTokenResponse)
def change_queue_status(
    token_id: int,
    payload: QueueTokenStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor", "receptionist"))
):
    """Advances or updates the status of a token in today's live queue."""
    return services.update_queue_status(db, staff_id=current_user.id, token_id=token_id, status=payload.status)
