from datetime import timedelta
import pytest
from app.core import security
from app.core.exceptions import DoctorOSException

def test_password_hashing():
    password = "MySecurePassword123"
    hashed = security.get_password_hash(password)
    
    assert hashed != password
    assert security.verify_password(password, hashed) is True
    assert security.verify_password("wrong_password", hashed) is False

def test_jwt_tokens():
    user_id = 42
    role = "doctor"
    
    access_token = security.create_access_token(subject=user_id, role=role)
    payload = security.decode_token(access_token)
    
    assert payload.get("sub") == str(user_id)
    assert payload.get("role") == role
    assert "exp" in payload

def test_jwt_refresh_token():
    user_id = 99
    
    refresh_token = security.create_refresh_token(subject=user_id)
    payload = security.decode_token(refresh_token)
    
    assert payload.get("sub") == str(user_id)
    assert payload.get("type") == "refresh"
    assert "role" not in payload

def test_decode_invalid_token():
    with pytest.raises(DoctorOSException) as exc_info:
        security.decode_token("invalid.token.signature")
    assert exc_info.value.code == "UNAUTHORIZED"
