from datetime import date
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.reports import services
from app.modules.reports.schemas import (
    AppointmentSummaryResponse, RevenueSummaryResponse, PatientVisitHistoryResponse
)

router = APIRouter(tags=["Analytics & Reports"])

@router.get("/reports/appointments-summary", response_model=AppointmentSummaryResponse)
def get_appointments_summary_report(
    start_date: date = Query(..., description="Start date for summary metrics"),
    end_date: date = Query(..., description="End date for summary metrics"),
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor", "receptionist"))
):
    """Retrieves appointment booking metrics grouped by status. Accessible by Doctor or Receptionist."""
    return services.get_appointments_summary(db, start_date=start_date, end_date=end_date)

@router.get("/reports/revenue-summary", response_model=RevenueSummaryResponse)
def get_revenue_summary_report(
    start_date: date = Query(..., description="Start date for revenue metrics"),
    end_date: date = Query(..., description="End date for revenue metrics"),
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor", "receptionist"))
):
    """Retrieves total billed, collected, and pending revenue summaries. Accessible by Doctor or Receptionist."""
    return services.get_revenue_summary(db, start_date=start_date, end_date=end_date)

@router.get("/reports/patient-visit-history", response_model=PatientVisitHistoryResponse)
def get_patient_visit_history_report(
    patient_id: int = Query(..., description="Target patient ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """
    Compiles full, longitudinal clinical chart history for a patient.
    Restricted to Doctor role only (R-REP-01).
    """
    return services.get_patient_visit_history(db, patient_id=patient_id)
