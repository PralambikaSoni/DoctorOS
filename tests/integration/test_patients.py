import pytest
from app.core import security
from app.modules.auth.models import User, UserRole
from app.modules.patients.models import Patient

def test_list_and_search_patients(client, db_session):
    # Seed staff & patients
    doc = User(email="doc@test.com", hashed_password="pwd", role=UserRole.DOCTOR, full_name="Doc", is_active=True)
    db_session.add(doc)
    
    p1 = Patient(full_name="Alice Smith", phone="1234567890", email="alice@test.com", is_active=True)
    p2 = Patient(full_name="Bob Jones", phone="9876543210", email="bob@test.com", is_active=True)
    db_session.add_all([p1, p2])
    db_session.commit()
    
    token = security.create_access_token(subject=doc.id, role="doctor")
    headers = {"Authorization": f"Bearer {token}"}
    
    # List patients
    response = client.get("/api/v1/patients", headers=headers)
    assert response.status_code == 200
    assert response.json()["total"] == 2
    
    # Search by name
    response = client.get("/api/v1/patients?q=alice", headers=headers)
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["full_name"] == "Alice Smith"

def test_patient_creation_phone_dedup(client, db_session):
    # Seed receptionist
    recep = User(email="recep@test.com", hashed_password="pwd", role=UserRole.RECEPTIONIST, full_name="Recep", is_active=True)
    db_session.add(recep)
    db_session.commit()
    
    token = security.create_access_token(subject=recep.id, role="receptionist")
    headers = {"Authorization": f"Bearer {token}"}
    
    payload = {
        "full_name": "Charlie Brown",
        "phone": "+91 9898989898",
        "email": "charlie@test.com"
    }
    
    # 1. First creation -> Succeeds
    response = client.post("/api/v1/patients", json=payload, headers=headers)
    assert response.status_code == 201
    
    # 2. Second creation with duplicate phone -> Fails with 409 Conflict
    response = client.post("/api/v1/patients", json=payload, headers=headers)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "PATIENT_PHONE_EXISTS"
    
    # 3. Create duplicate passing force=true -> Succeeds
    response = client.post("/api/v1/patients?force=true", json=payload, headers=headers)
    assert response.status_code == 201
    assert response.json()["phone"] == "+91 9898989898"

def test_patient_soft_delete(client, db_session):
    # Seed doctor and patient
    doc = User(email="doc@test.com", hashed_password="pwd", role=UserRole.DOCTOR, full_name="Doc", is_active=True)
    db_session.add(doc)
    
    patient = Patient(full_name="Alice Smith", phone="1234567890", email="alice@test.com", is_active=True)
    db_session.add(patient)
    db_session.commit()
    
    doc_token = security.create_access_token(subject=doc.id, role="doctor")
    
    # Soft delete (deactivate)
    response = client.delete(f"/api/v1/patients/{patient.id}", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 204
    
    # Verify deactivated
    response = client.get(f"/api/v1/patients/{patient.id}", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 404

def test_patient_role_isolation(client, db_session):
    # Seed 2 Patients and 1 Doctor
    u1 = User(email="pat1@test.com", hashed_password="pwd", role=UserRole.PATIENT, full_name="Patient One", is_active=True)
    u2 = User(email="pat2@test.com", hashed_password="pwd", role=UserRole.PATIENT, full_name="Patient Two", is_active=True)
    db_session.add_all([u1, u2])
    db_session.commit()
    
    p1 = Patient(user_id=u1.id, full_name="Patient One", phone="1111111111", is_active=True)
    p2 = Patient(user_id=u2.id, full_name="Patient Two", phone="2222222222", is_active=True)
    db_session.add_all([p1, p2])
    db_session.commit()
    
    t1 = security.create_access_token(subject=u1.id, role="patient")
    t2 = security.create_access_token(subject=u2.id, role="patient")
    
    # 1. Patient 1 fetches Patient 1 -> Success
    response = client.get(f"/api/v1/patients/{p1.id}", headers={"Authorization": f"Bearer {t1}"})
    assert response.status_code == 200
    
    # 2. Patient 1 fetches Patient 2 -> Forbidden 403
    response = client.get(f"/api/v1/patients/{p2.id}", headers={"Authorization": f"Bearer {t1}"})
    assert response.status_code == 403
    
    # 3. Patient 1 updates their contact info -> Success
    update_payload = {"phone": "1234567890", "address": "New Patient Home"}
    response = client.put(f"/api/v1/patients/{p1.id}", json=update_payload, headers={"Authorization": f"Bearer {t1}"})
    assert response.status_code == 200
    assert response.json()["phone"] == "1234567890"
    
    # 4. Patient 1 tries to update their full_name -> Bad Request 400 (Read Only)
    forbidden_payload = {"full_name": "New Name"}
    response = client.put(f"/api/v1/patients/{p1.id}", json=forbidden_payload, headers={"Authorization": f"Bearer {t1}"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "READ_ONLY_FIELD"
