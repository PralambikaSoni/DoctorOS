from datetime import datetime, timedelta
from typing import Any
from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import DoctorOSException
from app.modules.auth.models import User

import bcrypt

# Optional oauth2 scheme for OpenAPI integration
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8")
        )
    except Exception:
        return False

def get_password_hash(password: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")

def create_access_token(subject: int, role: str, expires_delta: timedelta | None = None) -> str:
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode = {"exp": expire, "sub": str(subject), "role": role}
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt

def create_refresh_token(subject: int, expires_delta: timedelta | None = None) -> str:
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode = {"exp": expire, "sub": str(subject), "type": "refresh"}
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt

def decode_token(token: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except JWTError:
        raise DoctorOSException(
            code="UNAUTHORIZED",
            message="Could not validate credentials",
            status_code=401
        )

def get_token_from_request(request: Request) -> str | None:
    # 1. Try to get Bearer token from Authorization header
    authorization: str = request.headers.get("Authorization")
    if authorization and authorization.startswith("Bearer "):
        return authorization.split(" ")[1]
    
    # 2. Try to get token from access_token cookie (useful for server-rendered Jinja2 views)
    return request.cookies.get("access_token")

def get_current_user(
    request: Request,
    db: Session = Depends(get_db)
) -> User:
    token = get_token_from_request(request)
    if not token:
        raise DoctorOSException(
            code="UNAUTHORIZED",
            message="Not authenticated",
            status_code=401
        )
    
    payload = decode_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise DoctorOSException(
            code="UNAUTHORIZED",
            message="Could not validate credentials",
            status_code=401
        )
        
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise DoctorOSException(
            code="USER_NOT_FOUND",
            message="User not found",
            status_code=404
        )
    if not user.is_active:
        raise DoctorOSException(
            code="USER_INACTIVE",
            message="User is inactive",
            status_code=400
        )
    return user

def require_role(*roles: str):
    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise DoctorOSException(
                code="FORBIDDEN",
                message="You do not have permission to access this resource",
                status_code=403
            )
        return current_user
    return dependency
