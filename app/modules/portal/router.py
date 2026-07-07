from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.patients.schemas import PatientResponse
from app.modules.appointments.schemas import AppointmentResponse
from app.modules.prescriptions.schemas import PrescriptionResponse
from app.modules.billing.schemas import InvoiceResponse
from app.modules.portal import services
from app.modules.portal.schemas import PortalDashboardResponse, PortalProfileUpdate

router = APIRouter(tags=["Patient Portal"])

@router.get("/portal/dashboard", response_model=PortalDashboardResponse)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("patient"))
):
    """Retrieves next appointment, latest prescription, and pending invoice for the patient. Patient only."""
    return services.get_portal_dashboard(db, patient_user_id=current_user.id)

@router.get("/portal/appointments", response_model=list[AppointmentResponse])
def get_my_appointments(
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("patient"))
):
    """Retrieves the list of appointments for the logged-in patient. Patient only."""
    return services.get_portal_appointments(db, patient_user_id=current_user.id)

@router.get("/portal/prescriptions", response_model=list[PrescriptionResponse])
def get_my_prescriptions(
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("patient"))
):
    """Retrieves the list of prescriptions for the logged-in patient. Patient only."""
    return services.get_portal_prescriptions(db, patient_user_id=current_user.id)

@router.get("/portal/invoices", response_model=list[InvoiceResponse])
def get_my_invoices(
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("patient"))
):
    """Retrieves the list of invoices/bills for the logged-in patient. Patient only."""
    return services.get_portal_invoices(db, patient_user_id=current_user.id)

@router.get("/portal/profile", response_model=PatientResponse)
def get_my_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("patient"))
):
    """Retrieves the profile details of the logged-in patient. Patient only."""
    return services.get_portal_profile(db, patient_user_id=current_user.id)

@router.put("/portal/profile", response_model=PatientResponse)
def update_my_profile(
    payload: PortalProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("patient"))
):
    """Updates contact details and demographics on the patient profile. Patient only."""
    return services.update_portal_profile(db, patient_user_id=current_user.id, schema=payload)
