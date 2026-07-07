from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.clinic import services
from app.modules.clinic.schemas import ClinicResponse, ClinicUpdate, DoctorProfileResponse, DoctorProfileUpdate
from app.services import file_service

router = APIRouter(prefix="/clinic", tags=["Clinic & Doctor Profile"])

@router.get("/profile", response_model=ClinicResponse)
def get_clinic_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Retrieves the clinic's public/operational profile details. Accessible by any logged-in user."""
    return services.get_or_create_clinic(db)

@router.put("/profile", response_model=ClinicResponse)
def update_clinic_profile(
    payload: ClinicUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("admin"))
):
    """Updates the clinic's profile details. Admin role only."""
    return services.update_clinic(db, admin_id=current_user.id, schema=payload)

@router.post("/profile/logo", response_model=ClinicResponse)
def upload_clinic_logo(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("admin"))
):
    """Uploads the clinic's logo. Admin role only."""
    saved_path = file_service.save_upload(file, subfolder="branding")
    return services.update_clinic_logo(db, admin_id=current_user.id, file_path=saved_path)

@router.get("/doctor-profile", response_model=DoctorProfileResponse)
def get_doctor_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Retrieves the doctor's public/professional profile details. Accessible by any logged-in user."""
    return services.get_doctor_profile(db)

@router.put("/doctor-profile", response_model=DoctorProfileResponse)
def update_doctor_profile(
    payload: DoctorProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Updates the doctor's profile details. Doctor role only."""
    return services.update_doctor_profile(db, doctor_id=current_user.id, schema=payload)

@router.post("/doctor-profile/signature", response_model=DoctorProfileResponse)
def upload_doctor_signature(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Uploads the doctor's digital signature. Doctor role only."""
    saved_path = file_service.save_upload(file, subfolder="branding")
    return services.update_doctor_signature(db, doctor_id=current_user.id, file_path=saved_path)
