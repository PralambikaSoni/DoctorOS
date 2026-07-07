import pytest
from app.core import security
from app.modules.auth.models import User, UserRole
from app.modules.patients.models import Patient

def test_register_new_patient(client, db_session):
    # 1. Register a new patient portal account
    payload = {
        "full_name": "Rajesh Kumar",
        "email": "rajesh@test.com",
        "phone": "9876543210",
        "password": "Password123!"
    }
    response = client.post("/api/v1/auth/register-patient", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "user_id" in data
    
    # Verify both User and Patient entries were created and linked
    user = db_session.query(User).filter(User.email == "rajesh@test.com").first()
    assert user is not None
    assert user.role == UserRole.PATIENT
    
    patient = db_session.query(Patient).filter(Patient.user_id == user.id).first()
    assert patient is not None
    assert patient.full_name == "Rajesh Kumar"
    assert patient.phone == "9876543210"

def test_register_existing_patient_linking(client, db_session):
    # 1. Pre-seed a patient profile created by receptionist (without a user account)
    patient = Patient(
        full_name="Rajesh Kumar",
        phone="9876543210",
        email="rajesh@test.com",
        is_active=True
    )
    db_session.add(patient)
    db_session.commit()
    db_session.refresh(patient)
    
    payload = {
        "full_name": "Rajesh Kumar",
        "email": "rajesh@test.com",
        "phone": "9876543210",
        "password": "Password123!"
    }
    
    # 2. Attempt registration without confirmation -> should fail indicating linking is required
    response = client.post("/api/v1/auth/register-patient", json=payload)
    assert response.status_code == 409
    data = response.json()
    assert data["error"]["code"] == "LINK_CONFIRMATION_REQUIRED"
    
    # 3. Repeat with confirmation query parameter -> should succeed
    response = client.post("/api/v1/auth/register-patient?confirm_link=true", json=payload)
    assert response.status_code == 201
    
    # Verify patient record has been successfully linked to the user account
    db_session.refresh(patient)
    assert patient.user_id is not None
    
    user = db_session.query(User).filter(User.id == patient.user_id).first()
    assert user is not None
    assert user.email == "rajesh@test.com"

def test_login_and_logout(client, db_session):
    # Seed a staff account
    hashed_pwd = security.get_password_hash("Password123!")
    user = User(
        email="doctor@clinic.com",
        hashed_password=hashed_pwd,
        role=UserRole.DOCTOR,
        full_name="Dr. Sharma",
        is_active=True
    )
    db_session.add(user)
    db_session.commit()
    
    # 1. Login success
    response = client.post("/api/v1/auth/login", json={
        "email": "doctor@clinic.com",
        "password": "Password123!"
    })
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["role"] == "doctor"
    
    # Check cookies
    cookies = response.cookies
    assert "refresh_token" in cookies
    assert "access_token" in cookies
    
    # 2. Refresh token validation
    # Use client to hit refresh endpoint (sends refresh_token cookie automatically)
    response_refresh = client.post("/api/v1/auth/refresh")
    assert response_refresh.status_code == 200
    assert "access_token" in response_refresh.json()
    
    # 3. Logout
    response_logout = client.post("/api/v1/auth/logout")
    assert response_logout.status_code == 200
    # Cookies should be cleared (max_age/expires expired or set to empty)
    assert response_logout.cookies.get("refresh_token") == "" or response_logout.cookies.get("refresh_token") is None

def test_role_protection(client, db_session):
    # Seed a Patient user
    hashed_pwd = security.get_password_hash("Password123!")
    patient_user = User(
        email="patient@test.com",
        hashed_password=hashed_pwd,
        role=UserRole.PATIENT,
        full_name="Patient User",
        is_active=True
    )
    # Seed an Admin user
    admin_user = User(
        email="admin@test.com",
        hashed_password=hashed_pwd,
        role=UserRole.ADMIN,
        full_name="Admin User",
        is_active=True
    )
    db_session.add_all([patient_user, admin_user])
    db_session.commit()
    
    # 1. Obtain tokens
    pat_token = security.create_access_token(subject=patient_user.id, role="patient")
    adm_token = security.create_access_token(subject=admin_user.id, role="admin")
    
    # 2. Try accessing Admin-only GET /users without authentication -> should return 401
    response = client.get("/api/v1/users")
    assert response.status_code == 401
    
    # 3. Try with Patient authentication -> should return 403 Forbidden
    headers = {"Authorization": f"Bearer {pat_token}"}
    response = client.get("/api/v1/users", headers=headers)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"
    
    # 4. Try with Admin authentication -> should succeed (returns empty array list)
    headers = {"Authorization": f"Bearer {adm_token}"}
    response = client.get("/api/v1/users", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)
