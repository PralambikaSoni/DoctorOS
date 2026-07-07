from fastapi import APIRouter, Depends, File, UploadFile, Query, status
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.patients import services
from app.modules.patients.models import DocumentCategory
from app.modules.patients.schemas import (
    PatientCreate, PatientUpdate, PatientResponse,
    FamilyMemberCreate, FamilyMemberUpdate, FamilyMemberResponse,
    DocumentResponse, PatientListResponse
)

router = APIRouter(prefix="/patients", tags=["Patient Management"])

@router.get("", response_model=PatientListResponse)
def search_patients(
    q: str | None = Query(None, description="Search by patient full name"),
    phone: str | None = Query(None, description="Search by phone number"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor", "receptionist"))
):
    """Lists and searches patient profiles. Staff only."""
    return services.list_patients(db, query=q, phone=phone, page=page, page_size=page_size)

@router.post("", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
def create_patient_profile(
    payload: PatientCreate,
    force: bool = Query(False, description="Bypass phone number duplication block"),
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor", "receptionist"))
):
    """Creates a new patient profile. Implements R-PAT-01 phone dedup checks."""
    return services.create_patient(db, staff_id=current_user.id, schema=payload, force=force)

@router.get("/{id}", response_model=PatientResponse)
def get_patient_profile(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Retrieves full details of a single patient profile. Scoped/isolated for Patient role."""
    # Check if patient role is accessing their own data
    if current_user.role.value == "patient":
        # Enforce that patient can only access their own linked patient profile
        patient = services.get_patient_by_id(db, patient_id=id)
        if patient.user_id != current_user.id:
            from app.core.exceptions import DoctorOSException
            raise DoctorOSException(
                code="FORBIDDEN",
                message="Access denied: patient data isolation check failed.",
                status_code=403
            )
        return patient
        
    return services.get_patient_by_id(db, patient_id=id)

@router.put("/{id}", response_model=PatientResponse)
def update_patient_profile(
    id: int,
    payload: PatientUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Updates a patient's demographic details. Scoped/isolated for Patient role."""
    return services.update_patient(db, acting_user=current_user, patient_id=id, schema=payload)

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Soft-deactivates a patient profile (no hard-deletes). Doctor only."""
    services.soft_delete_patient(db, doctor_id=current_user.id, patient_id=id)
    return

# ----------------- Family Members Sub-resources -----------------

@router.get("/{id}/family-members", response_model=list[FamilyMemberResponse])
def get_family_members(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Lists family members linked to a patient profile."""
    return services.list_family_members(db, acting_user=current_user, patient_id=id)

@router.post("/{id}/family-members", response_model=FamilyMemberResponse, status_code=status.HTTP_201_CREATED)
def add_family_member(
    id: int,
    payload: FamilyMemberCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Adds a family member under a patient profile."""
    return services.create_family_member(db, acting_user=current_user, patient_id=id, schema=payload)

@router.put("/{id}/family-members/{fm_id}", response_model=FamilyMemberResponse)
def update_family_member(
    id: int,
    fm_id: int,
    payload: FamilyMemberUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Updates details of a family member."""
    return services.update_family_member(db, acting_user=current_user, patient_id=id, fm_id=fm_id, schema=payload)

@router.delete("/{id}/family-members/{fm_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_family_member(
    id: int,
    fm_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Deletes a family member."""
    services.delete_family_member(db, acting_user=current_user, patient_id=id, fm_id=fm_id)
    return

# ----------------- Documents Sub-resources -----------------

@router.get("/{id}/documents", response_model=list[DocumentResponse])
def get_patient_documents(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Lists files uploaded for a patient profile."""
    return services.list_patient_documents(db, acting_user=current_user, patient_id=id)

@router.post("/{id}/documents", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
def upload_document(
    id: int,
    category: DocumentCategory = Query(DocumentCategory.OTHER),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Uploads a medical document (e.g. lab report) for a patient."""
    return services.upload_patient_document(db, acting_user=current_user, patient_id=id, file=file, category=category)

@router.delete("/{id}/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_document(
    id: int,
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor", "receptionist"))
):
    """Deletes an uploaded document. Staff only."""
    services.delete_patient_document(db, acting_user=current_user, patient_id=id, doc_id=doc_id)
    return
