from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.core import security
from app.core.exceptions import DoctorOSException
from app.modules.auth.models import User, UserRole
from app.modules.patients.models import Patient
from app.services import audit_service

def authenticate_user(db: Session, email: str, password: str) -> User:
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise DoctorOSException(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password",
            status_code=401
        )
    if not user.is_active:
        raise DoctorOSException(
            code="USER_INACTIVE",
            message="User account is deactivated",
            status_code=400
        )
    if not security.verify_password(password, user.hashed_password):
        raise DoctorOSException(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password",
            status_code=401
        )
    return user

def create_tokens_for_user(db: Session, user: User) -> dict:
    access_token = security.create_access_token(subject=user.id, role=user.role.value)
    refresh_token = security.create_refresh_token(subject=user.id)
    
    user.last_login_at = datetime.utcnow()
    db.commit()
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "role": user.role.value,
        "user_id": user.id
    }

def register_patient(db: Session, full_name: str, email: str, phone: str, password: str, confirm_link: bool = False) -> User:
    # 1. Check if a User account already exists with this email
    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user:
        raise DoctorOSException(
            code="EMAIL_EXISTS",
            message="A user with this email already exists",
            status_code=400
        )
    
    # 2. Check for duplicate patient record by phone (R-PAT-01 / R-PAT-02)
    # Check if a patient record with the same phone exists
    existing_patient = db.query(Patient).filter(Patient.phone == phone).first()
    
    linked_patient = None
    if existing_patient:
        # If existing patient already has a user login linked
        if existing_patient.user_id is not None:
            raise DoctorOSException(
                code="PATIENT_ALREADY_REGISTERED",
                message="A patient portal account is already registered for this phone number.",
                status_code=400
            )
        # If it exists but has no user login linked, trigger confirmation step (R-PAT-02)
        if not confirm_link:
            raise DoctorOSException(
                code="LINK_CONFIRMATION_REQUIRED",
                message="An existing patient profile matches your phone number. Would you like to link your account?",
                status_code=409
            )
        linked_patient = existing_patient

    # 3. Create the User account
    hashed_pwd = security.get_password_hash(password)
    user = User(
        email=email,
        hashed_password=hashed_pwd,
        role=UserRole.PATIENT,
        full_name=full_name,
        phone=phone,
        is_active=True
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # 4. Handle linking or new Patient profile creation
    if linked_patient:
        linked_patient.user_id = user.id
        if not linked_patient.email:
            linked_patient.email = email
        db.commit()
        
        audit_service.log_action(
            db=db,
            user_id=user.id,
            action="patient.register_linked",
            entity_type="patient",
            entity_id=linked_patient.id,
            details={"email": email, "phone": phone}
        )
    else:
        new_patient = Patient(
            user_id=user.id,
            full_name=full_name,
            phone=phone,
            email=email,
            is_active=True
        )
        db.add(new_patient)
        db.commit()
        db.refresh(new_patient)
        
        audit_service.log_action(
            db=db,
            user_id=user.id,
            action="patient.register_new",
            entity_type="patient",
            entity_id=new_patient.id,
            details={"email": email, "phone": phone}
        )
        
    return user
