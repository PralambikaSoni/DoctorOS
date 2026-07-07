import pytest
from datetime import date, time
from app.core import security
from app.modules.auth.models import User, UserRole
from app.modules.patients.models import Patient
from app.modules.appointments.models import Appointment, AppointmentStatus

def test_patient_portal_dashboard_and_scoping(client, db_session):
    # Seed Doctor, Patient A, Patient B
    doc = User(email="doc@test.com", hashed_password="pwd", role=UserRole.DOCTOR, full_name="Dr. Sharma", is_active=True)
    pat_a_user = User(email="pata@test.com", hashed_password="pwd", role=UserRole.PATIENT, full_name="Alice Smith", is_active=True)
    pat_b_user = User(email="patb@test.com", hashed_password="pwd", role=UserRole.PATIENT, full_name="Bob Jones", is_active=True)
    db_session.add_all([doc, pat_a_user, pat_b_user])
    db_session.commit()
    
    p_a = Patient(user_id=pat_a_user.id, full_name="Alice Smith", phone="1234567890", is_active=True)
    p_b = Patient(user_id=pat_b_user.id, full_name="Bob Jones", phone="0987654321", is_active=True)
    db_session.add_all([p_a, p_b])
    db_session.commit()
    
    # Next Appointment for Alice
    today = date.today()
    appt = Appointment(patient_id=p_a.id, appointment_date=today, appointment_time=time(10, 0), source="receptionist", status=AppointmentStatus.SCHEDULED)
    db_session.add(appt)
    db_session.commit()
    
    # Access Tokens
    doc_token = security.create_access_token(subject=doc.id, role="doctor")
    pat_a_token = security.create_access_token(subject=pat_a_user.id, role="patient")
    pat_b_token = security.create_access_token(subject=pat_b_user.id, role="patient")
    
    # 1. Doctor tries to view patient portal -> Fails with 403
    response = client.get("/api/v1/portal/dashboard", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 403
    
    # 2. Patient A retrieves portal dashboard -> Scoped to Patient A
    response = client.get("/api/v1/portal/dashboard", headers={"Authorization": f"Bearer {pat_a_token}"})
    assert response.status_code == 200
    dash = response.json()
    assert dash["next_appointment"]["id"] == appt.id
    
    # 3. Patient B retrieves portal dashboard -> Returns empty next appointment (implicit scoping R-SEC-01)
    response = client.get("/api/v1/portal/dashboard", headers={"Authorization": f"Bearer {pat_b_token}"})
    assert response.status_code == 200
    dash_b = response.json()
    assert dash_b["next_appointment"] is None
    
    # 4. Patient A retrieves profile
    response = client.get("/api/v1/portal/profile", headers={"Authorization": f"Bearer {pat_a_token}"})
    assert response.status_code == 200
    assert response.json()["full_name"] == "Alice Smith"
    
    # 5. Patient A updates profile contact details -> Success
    update_payload = {
        "email": "alice_new@test.com",
        "address": "456 Oak Street"
    }
    response = client.put("/api/v1/portal/profile", json=update_payload, headers={"Authorization": f"Bearer {pat_a_token}"})
    assert response.status_code == 200
    assert response.json()["email"] == "alice_new@test.com"
    assert response.json()["address"] == "456 Oak Street"
    
    # 6. Verify name & gender remain unchanged (immutable fields)
    db_session.refresh(p_a)
    assert p_a.full_name == "Alice Smith"
