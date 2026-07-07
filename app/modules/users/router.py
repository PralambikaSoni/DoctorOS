from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.users import services
from app.modules.users.schemas import StaffCreate, StaffUpdate, ResetPasswordPayload, UserResponse

router = APIRouter(
    prefix="/users",
    tags=["User Management"],
    dependencies=[Depends(security.require_role("admin"))] # Admin-only endpoints
)

@router.get("", response_model=list[UserResponse])
def get_staff_users(db: Session = Depends(get_db)):
    return services.list_staff_users(db)

@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_staff(
    payload: StaffCreate,
    current_user: User = Depends(security.get_current_user),
    db: Session = Depends(get_db)
):
    return services.create_staff_user(db, admin_id=current_user.id, schema=payload)

@router.get("/{id}", response_model=UserResponse)
def get_user_details(id: int, db: Session = Depends(get_db)):
    return services.get_user_by_id(db, user_id=id)

@router.put("/{id}", response_model=UserResponse)
def update_user(
    id: int,
    payload: StaffUpdate,
    current_user: User = Depends(security.get_current_user),
    db: Session = Depends(get_db)
):
    return services.update_staff_user(db, admin_id=current_user.id, user_id=id, schema=payload)

@router.post("/{id}/reset-password")
def reset_user_password(
    id: int,
    payload: ResetPasswordPayload,
    current_user: User = Depends(security.get_current_user),
    db: Session = Depends(get_db)
):
    services.reset_password(db, admin_id=current_user.id, user_id=id, new_password=payload.new_password)
    return {"message": "Password reset successful"}

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_staff(
    id: int,
    current_user: User = Depends(security.get_current_user),
    db: Session = Depends(get_db)
):
    services.deactivate_user(db, admin_id=current_user.id, user_id=id)
    return
