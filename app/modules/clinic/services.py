from decimal import Decimal
from sqlalchemy.orm import Session
from app.core.exceptions import DoctorOSException
from app.modules.auth.models import User, UserRole
from app.modules.clinic.models import Clinic, DoctorProfile
from app.modules.clinic.schemas import ClinicUpdate, DoctorProfileUpdate
from app.services import audit_service

def get_or_create_clinic(db: Session) -> Clinic:
    """
    Fetches the single clinic profile. If it doesn't exist, it creates a default one.
    This enforces the single-clinic concept (row ID = 1) for V1.
    """
    clinic = db.query(Clinic).filter(Clinic.id == 1).first()
    if not clinic:
        clinic = Clinic(
            id=1,
            name="Dr. Anoop Sharma Clinic",
            address="Swastik Apartment, Wardhaman Nagar, Nagpur",
            phone="+91 9423680792",
            email="dranoop06@gmail.com",
            consultation_fee_default=Decimal("500.00"),
            timezone="Asia/Kolkata"
        )
        db.add(clinic)
        db.commit()
        db.refresh(clinic)
    return clinic

def update_clinic(db: Session, admin_id: int, schema: ClinicUpdate) -> Clinic:
    clinic = get_or_create_clinic(db)
    
    updates = {}
    for field, value in schema.model_dump(exclude_unset=True).items():
        setattr(clinic, field, value)
        updates[field] = str(value) if value is not None else None
        
    db.commit()
    db.refresh(clinic)
    
    if updates:
        audit_service.log_action(
            db=db,
            user_id=admin_id,
            action="clinic.update",
            entity_type="clinic",
            entity_id=clinic.id,
            details=updates
        )
        
    return clinic

def get_doctor_profile(db: Session) -> DoctorProfile:
    """
    Fetches the doctor's profile. If it doesn't exist, it looks for the first doctor user
    and initializes a profile for them.
    """
    profile = db.query(DoctorProfile).first()
    if not profile:
        doc_user = db.query(User).filter(User.role == UserRole.DOCTOR).first()
        if doc_user:
            profile = DoctorProfile(
                user_id=doc_user.id,
                qualification="BHMS, CCMP",
                specialization="General Physician",
                registration_number="25166",
                bio="Consultant Doctor | Skin, Heart & Diabetes Specialist",
                years_of_experience=25
            )
            db.add(profile)
            db.commit()
            db.refresh(profile)
        else:
            raise DoctorOSException(
                code="DOCTOR_PROFILE_NOT_FOUND",
                message="No doctor user account exists to link a profile to.",
                status_code=404
            )
    return profile

def update_doctor_profile(db: Session, doctor_id: int, schema: DoctorProfileUpdate) -> DoctorProfile:
    profile = get_doctor_profile(db)
    
    # Verify the user requesting the update is the doctor owning the profile
    if profile.user_id != doctor_id:
        raise DoctorOSException(
            code="FORBIDDEN",
            message="You do not have permission to update this doctor profile",
            status_code=403
        )
        
    updates = {}
    for field, value in schema.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
        updates[field] = value
        
    db.commit()
    db.refresh(profile)
    
    if updates:
        audit_service.log_action(
            db=db,
            user_id=doctor_id,
            action="doctor_profile.update",
            entity_type="doctor_profile",
            entity_id=profile.id,
            details=updates
        )
        
    return profile

def update_doctor_signature(db: Session, doctor_id: int, file_path: str) -> DoctorProfile:
    profile = get_doctor_profile(db)
    
    if profile.user_id != doctor_id:
        raise DoctorOSException(
            code="FORBIDDEN",
            message="You do not have permission to update this signature image",
            status_code=403
        )
        
    old_signature = profile.signature_image_path
    profile.signature_image_path = file_path
    db.commit()
    db.refresh(profile)
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="doctor_profile.update_signature",
        entity_type="doctor_profile",
        entity_id=profile.id,
        details={"old_path": old_signature, "new_path": file_path}
    )
    
    return profile

def update_clinic_logo(db: Session, admin_id: int, file_path: str) -> Clinic:
    clinic = get_or_create_clinic(db)
    
    old_logo = clinic.logo_path
    clinic.logo_path = file_path
    db.commit()
    db.refresh(clinic)
    
    audit_service.log_action(
        db=db,
        user_id=admin_id,
        action="clinic.update_logo",
        entity_type="clinic",
        entity_id=clinic.id,
        details={"old_path": old_logo, "new_path": file_path}
    )
    
    return clinic
