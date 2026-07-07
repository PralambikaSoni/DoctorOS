import io
import pytest
from app.core import security
from app.modules.auth.models import User, UserRole

def test_get_clinic_profile(client, db_session):
    # Seed a staff account
    user = User(email="test@test.com", hashed_password="pwd", role=UserRole.RECEPTIONIST, full_name="Recep", is_active=True)
    db_session.add(user)
    db_session.commit()
    
    token = security.create_access_token(subject=user.id, role="receptionist")
    headers = {"Authorization": f"Bearer {token}"}
    
    response = client.get("/api/v1/clinic/profile", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Dr. Anoop Sharma Clinic"

def test_update_clinic_profile_authorization(client, db_session):
    # Seed Admin and Receptionist
    admin = User(email="admin@test.com", hashed_password="pwd", role=UserRole.ADMIN, full_name="Admin", is_active=True)
    recep = User(email="recep@test.com", hashed_password="pwd", role=UserRole.RECEPTIONIST, full_name="Recep", is_active=True)
    db_session.add_all([admin, recep])
    db_session.commit()
    
    admin_token = security.create_access_token(subject=admin.id, role="admin")
    recep_token = security.create_access_token(subject=recep.id, role="receptionist")
    
    payload = {"name": "New Clinic Name", "address": "New Address"}
    
    # 1. Update from Receptionist -> Should fail (403)
    response = client.put("/api/v1/clinic/profile", json=payload, headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 403
    
    # 2. Update from Admin -> Should succeed (200)
    response = client.put("/api/v1/clinic/profile", json=payload, headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    assert response.json()["name"] == "New Clinic Name"

def test_doctor_profile_crud_and_upload(client, db_session):
    # Seed Doctor and Admin
    doctor = User(email="doc@test.com", hashed_password="pwd", role=UserRole.DOCTOR, full_name="Doctor", is_active=True)
    admin = User(email="admin@test.com", hashed_password="pwd", role=UserRole.ADMIN, full_name="Admin", is_active=True)
    db_session.add_all([doctor, admin])
    db_session.commit()
    
    doc_token = security.create_access_token(subject=doctor.id, role="doctor")
    admin_token = security.create_access_token(subject=admin.id, role="admin")
    
    # 1. Get Doctor Profile -> Should initialize default
    response = client.get("/api/v1/clinic/doctor-profile", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 200
    assert response.json()["registration_number"] == "25166"
    
    # 2. Update from Admin -> Should fail (403)
    payload = {"qualification": "BHMS, MD"}
    response = client.put("/api/v1/clinic/doctor-profile", json=payload, headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 403
    
    # 3. Update from Doctor -> Should succeed
    response = client.put("/api/v1/clinic/doctor-profile", json=payload, headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 200
    assert response.json()["qualification"] == "BHMS, MD"
    
    # 4. Upload signature from Doctor -> Should succeed
    file_content = b"fake_png_data"
    file = ("signature.png", io.BytesIO(file_content), "image/png")
    
    response = client.post(
        "/api/v1/clinic/doctor-profile/signature",
        files={"file": file},
        headers={"Authorization": f"Bearer {doc_token}"}
    )
    assert response.status_code == 200
    assert response.json()["signature_image_path"] is not None
