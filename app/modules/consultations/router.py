from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import get_db
from app.core.exceptions import DoctorOSException
from app.modules.auth.models import User, UserRole
from app.modules.consultations import services
from app.modules.consultations.schemas import (
    ConsultationCreate, ConsultationUpdate, ConsultationResponse, ConsultationReceptionistResponse,
    DiagnosisCreate, DiagnosisResponse, LabTestCreate, LabTestResponse,
    RadiologyCreate, RadiologyResponse, MedicalHistoryCreate, MedicalHistoryResponse
)

router = APIRouter(tags=["Consultations & Clinical Records"])

@router.post("/consultations", response_model=ConsultationResponse, status_code=status.HTTP_201_CREATED)
def start_new_consultation(
    payload: ConsultationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Starts a clinical consultation session for checked-in appointments. Doctor only."""
    return services.start_consultation(db, doctor_id=current_user.id, appointment_id=payload.appointment_id)

@router.get("/consultations/{id}")
def get_consultation_details(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """
    Retrieves the clinical consultation details.
    - Receptionists only get metadata (clinical logs stripped, R-CONS-01).
    - Doctors & owning Patients get full clinical details.
    """
    consultation = services.get_consultation_by_id(db, acting_user=current_user, consultation_id=id)
    if current_user.role == UserRole.RECEPTIONIST:
        return ConsultationReceptionistResponse.model_validate(consultation)
    return ConsultationResponse.model_validate(consultation)

@router.put("/consultations/{id}", response_model=ConsultationResponse)
def update_consultation_metrics(
    id: int,
    payload: ConsultationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Updates complaints, notes, and patient vitals during in-progress consultation. Doctor only."""
    return services.update_consultation(db, doctor_id=current_user.id, consultation_id=id, schema=payload)

@router.put("/consultations/{id}/complete", response_model=ConsultationResponse)
def finalize_consultation(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Completes the consultation session, closing the queue token and emitting timeline logs. Doctor only (R-CONS-02)."""
    return services.complete_consultation(db, doctor_id=current_user.id, consultation_id=id)

# ----------------- Diagnoses Sub-resources -----------------

@router.post("/consultations/{id}/diagnoses", response_model=DiagnosisResponse, status_code=status.HTTP_201_CREATED)
def add_consultation_diagnosis(
    id: int,
    payload: DiagnosisCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Records a diagnosis against a consultation session. Doctor only."""
    return services.add_diagnosis(db, doctor_id=current_user.id, consultation_id=id, schema=payload)

@router.delete("/consultations/{id}/diagnoses/{diag_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_consultation_diagnosis(
    id: int,
    diag_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Deletes a recorded diagnosis from the consultation. Doctor only."""
    services.delete_diagnosis(db, doctor_id=current_user.id, consultation_id=id, diag_id=diag_id)
    return

# ----------------- Recommendations Sub-resources -----------------

@router.post("/consultations/{id}/lab-recommendations", response_model=LabTestResponse, status_code=status.HTTP_201_CREATED)
def add_lab_test(
    id: int,
    payload: LabTestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Recommends a lab test for the patient. Doctor only."""
    return services.add_lab_recommendation(db, doctor_id=current_user.id, consultation_id=id, schema=payload)

@router.post("/consultations/{id}/radiology-recommendations", response_model=RadiologyResponse, status_code=status.HTTP_201_CREATED)
def add_radiology_study(
    id: int,
    payload: RadiologyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Recommends a radiology imaging study (X-ray, USG) for the patient. Doctor only."""
    return services.add_radiology_recommendation(db, doctor_id=current_user.id, consultation_id=id, schema=payload)

# ----------------- Patient Clinical History & History logs -----------------

@router.get("/patients/{id}/clinical-history")
def get_patient_clinical_history(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Retrieves full longitudinal timeline events and recorded medical histories. Scoped/isolated for Patient role."""
    return services.get_clinical_history(db, acting_user=current_user, patient_id=id)

@router.post("/patients/{id}/medical-history", response_model=MedicalHistoryResponse, status_code=status.HTTP_201_CREATED)
def record_patient_medical_history(
    id: int,
    payload: MedicalHistoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Records chronic illnesses, surgeries, or family clinical histories on the patient profile. Doctor only."""
    return services.add_medical_history(db, doctor_id=current_user.id, patient_id=id, schema=payload)
