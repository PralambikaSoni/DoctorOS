import pytest
from datetime import date, time, datetime
from app.core import security
from app.modules.auth.models import User, UserRole
from app.modules.patients.models import Patient
from app.modules.appointments.models import Appointment, AppointmentStatus, QueueToken

def test_consultation_lifecycle_and_auto_population(client, db_session):
    # Seed Doctor, Admin, Receptionist, Patient
    doc = User(email="doc@test.com", hashed_password="pwd", role=UserRole.DOCTOR, full_name="Dr. Sharma", is_active=True)
    admin = User(email="admin@test.com", hashed_password="pwd", role=UserRole.ADMIN, full_name="Admin", is_active=True)
    recep = User(email="recep@test.com", hashed_password="pwd", role=UserRole.RECEPTIONIST, full_name="Recep", is_active=True)
    db_session.add_all([doc, admin, recep])
    db_session.commit()
    
    p = Patient(
        full_name="Alice Smith",
        phone="1234567890",
        blood_group="O+",
        height_cm="165 cm",
        weight_kg="58 kg",
        known_allergies="Dust",
        is_active=True
    )
    db_session.add(p)
    db_session.commit()
    
    appt = Appointment(patient_id=p.id, appointment_date=date.today(), appointment_time=time(10, 0), source="receptionist", status=AppointmentStatus.SCHEDULED)
    db_session.add(appt)
    db_session.commit()
    
    token = QueueToken(appointment_id=appt.id, token_number=1, queue_date=date.today())
    db_session.add(token)
    db_session.commit()
    
    doc_token = security.create_access_token(subject=doc.id, role="doctor")
    admin_token = security.create_access_token(subject=admin.id, role="admin")
    recep_token = security.create_access_token(subject=recep.id, role="receptionist")
    
    # 1. Admin tries to start consultation (R-SEC-02 Admin block) -> Fails with 403
    response = client.post("/api/v1/consultations", json={"appointment_id": appt.id}, headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 403
    
    # 2. Doctor starts consultation -> Succeeds and auto-populates height/weight from patient profile
    response = client.post("/api/v1/consultations", json={"appointment_id": appt.id}, headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 201
    c_data = response.json()
    c_id = c_data["id"]
    assert c_data["vitals_height"] == "165 cm"
    assert c_data["vitals_weight"] == "58 kg"
    assert c_data["status"] == "in_progress"
    
    # Verify appointment & queue token status moved to in_consultation
    db_session.refresh(appt)
    db_session.refresh(token)
    assert appt.status == AppointmentStatus.IN_CONSULTATION
    assert token.status == "in_consultation"
    
    # 3. Fetch details via Doctor -> Has demographics header summary
    response = client.get(f"/api/v1/consultations/{c_id}", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 200
    assert response.json()["patient_blood_group"] == "O+"
    assert response.json()["patient_known_allergies"] == "Dust"
    
    # 4. Fetch details via Receptionist (R-CONS-01 strip clinical details) -> Stripped representation
    response = client.get(f"/api/v1/consultations/{c_id}", headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 200
    recep_data = response.json()
    assert "chief_complaint" not in recep_data
    assert "clinical_notes" not in recep_data
    assert "diagnoses" not in recep_data
    assert recep_data["status"] == "in_progress"
    
    # 5. Doctor tries to complete consultation without diagnosis (R-CONS-02) -> Fails with 400 DIAGNOSIS_REQUIRED
    response = client.put(f"/api/v1/consultations/{c_id}/complete", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "DIAGNOSIS_REQUIRED"
    
    # 6. Add primary diagnosis
    diag_payload = {
        "diagnosis_text": "Mild Influenza",
        "is_primary": True
    }
    response = client.post(f"/api/v1/consultations/{c_id}/diagnoses", json=diag_payload, headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 201
    
    # 7. Doctor completes consultation -> Succeeds
    response = client.put(f"/api/v1/consultations/{c_id}/complete", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    
    db_session.refresh(appt)
    db_session.refresh(token)
    assert appt.status == AppointmentStatus.COMPLETED
    assert token.status == "done"
    
    # 8. Check patient clinical history timeline -> Consultation completed event registered
    response = client.get(f"/api/v1/patients/{p.id}/clinical-history", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 200
    history_data = response.json()
    assert len(history_data["timeline"]) > 0
    assert "Mild Influenza" in history_data["timeline"][0]["summary"]
