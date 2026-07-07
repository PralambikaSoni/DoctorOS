from fastapi import APIRouter, Depends, Request, Response, Query
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import get_db
from app.core.exceptions import DoctorOSException
from app.modules.auth import services
from app.modules.auth.models import User
from app.modules.auth.schemas import LoginRequest, TokenResponse, RegisterPatientRequest, UserMe

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/login", response_model=TokenResponse)
def login(
    response: Response,
    request: Request,
    payload: LoginRequest,
    db: Session = Depends(get_db)
):
    user = services.authenticate_user(db, payload.email, payload.password)
    tokens = services.create_tokens_for_user(db, user)
    
    # Set cookies
    is_secure = request.url.scheme == "https"
    response.set_cookie(
        key="refresh_token",
        value=tokens["refresh_token"],
        httponly=True,
        secure=is_secure,
        samesite="strict",
        max_age=7 * 24 * 3600  # 7 days
    )
    response.set_cookie(
        key="access_token",
        value=tokens["access_token"],
        httponly=False,  # Accessible by client JS if needed
        secure=is_secure,
        samesite="strict",
        max_age=30 * 60  # 30 minutes
    )
    
    return tokens

@router.post("/refresh")
def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
):
    refresh_token = request.cookies.get("refresh_token")
    if not refresh_token:
        raise DoctorOSException(
            code="UNAUTHORIZED",
            message="Refresh token missing",
            status_code=401
        )
    
    # Decode and validate refresh token
    payload = security.decode_token(refresh_token)
    if payload.get("type") != "refresh":
        raise DoctorOSException(
            code="UNAUTHORIZED",
            message="Invalid token type",
            status_code=401
        )
        
    user_id = payload.get("sub")
    if not user_id:
        raise DoctorOSException(
            code="UNAUTHORIZED",
            message="Invalid token payload",
            status_code=401
        )
        
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user or not user.is_active:
        raise DoctorOSException(
            code="UNAUTHORIZED",
            message="User inactive or not found",
            status_code=401
        )
        
    new_access_token = security.create_access_token(subject=user.id, role=user.role.value)
    
    is_secure = request.url.scheme == "https"
    response.set_cookie(
        key="access_token",
        value=new_access_token,
        httponly=False,
        secure=is_secure,
        samesite="strict",
        max_age=30 * 60
    )
    
    return {"access_token": new_access_token}

@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(key="refresh_token", samesite="strict")
    response.delete_cookie(key="access_token", samesite="strict")
    return {"message": "Successfully logged out"}

@router.post("/register-patient", status_code=201)
def register_patient_endpoint(
    payload: RegisterPatientRequest,
    confirm_link: bool = Query(False, description="Confirm linking to existing patient profile if contact details match"),
    db: Session = Depends(get_db)
):
    user = services.register_patient(
        db=db,
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        password=payload.password,
        confirm_link=confirm_link
    )
    return {"message": "Registration successful. Please log in.", "user_id": user.id}

@router.get("/me", response_model=UserMe)
def get_me(current_user: User = Depends(security.get_current_user)):
    return current_user
