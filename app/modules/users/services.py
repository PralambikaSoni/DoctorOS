from sqlalchemy.orm import Session
from app.core import security
from app.core.exceptions import DoctorOSException
from app.modules.auth.models import User, UserRole
from app.modules.users.schemas import StaffCreate, StaffUpdate
from app.services import audit_service

def list_staff_users(db: Session) -> list[User]:
    # Exclude patient role users for administrative staff lists
    return db.query(User).filter(User.role != UserRole.PATIENT).all()

def get_user_by_id(db: Session, user_id: int) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise DoctorOSException(
            code="USER_NOT_FOUND",
            message=f"User with id {user_id} does not exist",
            status_code=404
        )
    return user

def create_staff_user(db: Session, admin_id: int, schema: StaffCreate) -> User:
    existing_user = db.query(User).filter(User.email == schema.email).first()
    if existing_user:
        raise DoctorOSException(
            code="EMAIL_EXISTS",
            message="A user with this email already exists",
            status_code=400
        )
        
    hashed_pwd = security.get_password_hash(schema.password)
    new_user = User(
        email=schema.email,
        hashed_password=hashed_pwd,
        role=schema.role,
        full_name=schema.full_name,
        phone=schema.phone,
        is_active=True
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    # Audit log
    audit_service.log_action(
        db=db,
        user_id=admin_id,
        action="user.create",
        entity_type="user",
        entity_id=new_user.id,
        details={"role": new_user.role.value, "email": new_user.email}
    )
    
    return new_user

def update_staff_user(db: Session, admin_id: int, user_id: int, schema: StaffUpdate) -> User:
    user = get_user_by_id(db, user_id)
    
    updates = {}
    if schema.full_name is not None:
        user.full_name = schema.full_name
        updates["full_name"] = schema.full_name
    if schema.phone is not None:
        user.phone = schema.phone
        updates["phone"] = schema.phone
    if schema.role is not None:
        user.role = schema.role
        updates["role"] = schema.role.value
    if schema.is_active is not None:
        user.is_active = schema.is_active
        updates["is_active"] = schema.is_active
        
    db.commit()
    db.refresh(user)
    
    if updates:
        audit_service.log_action(
            db=db,
            user_id=admin_id,
            action="user.update",
            entity_type="user",
            entity_id=user.id,
            details=updates
        )
        
    return user

def reset_password(db: Session, admin_id: int, user_id: int, new_password: str) -> None:
    user = get_user_by_id(db, user_id)
    user.hashed_password = security.get_password_hash(new_password)
    db.commit()
    
    audit_service.log_action(
        db=db,
        user_id=admin_id,
        action="user.reset_password",
        entity_type="user",
        entity_id=user.id,
        details={"initiated_by": admin_id}
    )

def deactivate_user(db: Session, admin_id: int, user_id: int) -> None:
    user = get_user_by_id(db, user_id)
    user.is_active = False
    db.commit()
    
    audit_service.log_action(
        db=db,
        user_id=admin_id,
        action="user.deactivate",
        entity_type="user",
        entity_id=user.id,
        details={"status": "deactivated"}
    )
