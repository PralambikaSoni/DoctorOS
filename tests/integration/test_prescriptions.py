import pytest
import os
from datetime import date, time
from app.core import security
from app.modules.auth.models import User, UserRole
from app.modules.patients.models import Patient
from app.modules.appointments.models import Appointment, AppointmentStatus
from app.modules.consultations.models import Consultation
from app.modules.prescriptions.models import Prescription, PrescriptionItem, Medicine

def test_prescription_lifecycle_and_locks(client, db_session):
    # Seed Doctor, Patient A, Patient B
    doc = User(email="doc@test.com", hashed_password="pwd", role=UserRole.DOCTOR, full_name="Dr. Anoop Sharma", is_active=True)
    pat_a_user = User(email="pata@test.com", hashed_password="pwd", role=UserRole.PATIENT, full_name="Alice Smith", is_active=True)
    pat_b_user = User(email="patb@test.com", hashed_password="pwd", role=UserRole.PATIENT, full_name="Bob Jones", is_active=True)
    db_session.add_all([doc, pat_a_user, pat_b_user])
    db_session.commit()
    
    p_a = Patient(user_id=pat_a_user.id, full_name="Alice Smith", phone="1234567890", is_active=True)
    p_b = Patient(user_id=pat_b_user.id, full_name="Bob Jones", phone="0987654321", is_active=True)
    db_session.add_all([p_a, p_b])
    db_session.commit()
    
    # Consultation for Alice
    appt = Appointment(patient_id=p_a.id, appointment_date=date.today(), appointment_time=time(10, 0), source="receptionist", status=AppointmentStatus.IN_CONSULTATION)
    db_session.add(appt)
    db_session.commit()
    
    consult = Consultation(appointment_id=appt.id, doctor_user_id=doc.id, status="in_progress")
    db_session.add(consult)
    db_session.commit()
    
    # Access Tokens
    doc_token = security.create_access_token(subject=doc.id, role="doctor")
    pat_a_token = security.create_access_token(subject=pat_a_user.id, role="patient")
    pat_b_token = security.create_access_token(subject=pat_b_user.id, role="patient")
    
    # 1. Doctor registers a medicine reference
    med_payload = {
        "name": "Paracetamol 500mg",
        "generic_name": "Acetaminophen",
        "form": "tablet",
        "strength": "500mg"
    }
    response = client.post("/api/v1/medicines", json=med_payload, headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 201
    med_id = response.json()["id"]
    
    # 2. Doctor creates a prescription for Alice's consultation
    rx_payload = {
        "consultation_id": consult.id,
        "advice": "Drink plenty of water and rest.",
        "items": [
            {
                "medicine_id": med_id,
                "dosage": "1-0-1",
                "frequency": "After meals",
                "duration_days": 5,
                "special_instructions": "Take with warm water"
            }
        ]
    }
    response = client.post("/api/v1/prescriptions", json=rx_payload, headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 201
    rx_id = response.json()["id"]
    assert len(response.json()["items"]) == 1
    
    # 3. Doctor updates advice -> Success
    response = client.put(f"/api/v1/prescriptions/{rx_id}", json={"advice": "Take complete bed rest."}, headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 200
    assert response.json()["advice"] == "Take complete bed rest."
    
    # 4. Patient A retrieves own prescription -> Success
    response = client.get(f"/api/v1/prescriptions/{rx_id}", headers={"Authorization": f"Bearer {pat_a_token}"})
    assert response.status_code == 200
    
    # 5. Patient B tries to retrieve Alice's prescription (R-SEC-01 Patient Isolation) -> Fails with 403
    response = client.get(f"/api/v1/prescriptions/{rx_id}", headers={"Authorization": f"Bearer {pat_b_token}"})
    assert response.status_code == 403
    
    # 6. Doctor generates PDF -> Locks prescription (R-RX-01)
    response = client.post(f"/api/v1/prescriptions/{rx_id}/generate-pdf", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 200
    assert response.json()["is_locked"] is True
    assert response.json()["pdf_path"] is not None
    
    # 7. Doctor tries to update locked prescription -> Fails with 400 PRESCRIPTION_LOCKED
    response = client.put(f"/api/v1/prescriptions/{rx_id}", json={"advice": "Another change"}, headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "PRESCRIPTION_LOCKED"
    
    # 8. Doctor tries to add item to locked prescription -> Fails with 400 PRESCRIPTION_LOCKED
    add_item_payload = {
        "medicine_id": med_id,
        "dosage": "0-0-1",
        "duration_days": 3
    }
    response = client.post(f"/api/v1/prescriptions/{rx_id}/items", json=add_item_payload, headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "PRESCRIPTION_LOCKED"
    
    # 9. Download PDF -> Success
    response = client.get(f"/api/v1/prescriptions/{rx_id}/pdf", headers={"Authorization": f"Bearer {pat_a_token}"})
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    
    # Clean up generated PDF file
    rx_obj = db_session.query(Prescription).filter(Prescription.id == rx_id).first()
    if rx_obj and rx_obj.pdf_path:
        from app.services import file_service
        abs_path = file_service.get_upload_path(rx_obj.pdf_path)
        if os.path.exists(abs_path):
            os.remove(abs_path)
