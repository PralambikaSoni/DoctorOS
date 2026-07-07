import pytest
from datetime import date, time, datetime, timedelta
from app.core import security
from app.modules.auth.models import User, UserRole
from app.modules.patients.models import Patient
from app.modules.appointments.models import Appointment, AppointmentStatus, QueueToken, QueueTokenStatus

def test_available_slots_and_booking_overrides(client, db_session):
    # Seed Doctor, Receptionist, Patient
    doc = User(email="doc@test.com", hashed_password="pwd", role=UserRole.DOCTOR, full_name="Doc", is_active=True)
    pat_user = User(email="pat@test.com", hashed_password="pwd", role=UserRole.PATIENT, full_name="Patient", is_active=True)
    db_session.add_all([doc, pat_user])
    db_session.commit()
    
    p = Patient(user_id=pat_user.id, full_name="Patient", phone="1234567890", is_active=True)
    db_session.add(p)
    db_session.commit()
    
    doc_token = security.create_access_token(subject=doc.id, role="doctor")
    pat_token = security.create_access_token(subject=pat_user.id, role="patient")
    
    check_date = date.today() + timedelta(days=2) # 2 days in the future
    
    # 1. Get available slots -> returns list (should include "09:00", etc.)
    response = client.get(f"/api/v1/appointments/available-slots?date={check_date.isoformat()}", headers={"Authorization": f"Bearer {pat_token}"})
    assert response.status_code == 200
    slots = response.json()
    assert "09:00" in slots
    assert "10:00" in slots
    
    # 2. Patient books an appointment within clinic hours -> Success
    payload = {
        "appointment_date": check_date.isoformat(),
        "appointment_time": "10:00:00",
        "duration_minutes": 15,
        "reason_for_visit": "Checkup"
    }
    response = client.post("/api/v1/appointments", json=payload, headers={"Authorization": f"Bearer {pat_token}"})
    assert response.status_code == 201
    appt_id = response.json()["id"]
    
    # 3. Patient tries to book same slot (overlap check R-APPT-01) -> Fails with 400 APPOINTMENT_OVERLAP
    response = client.post("/api/v1/appointments", json=payload, headers={"Authorization": f"Bearer {pat_token}"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "APPOINTMENT_OVERLAP"
    
    # 4. Patient tries to book off-hours slot (e.g. 05:00:00) -> Fails with 400 OUT_OF_OPERATING_HOURS
    off_hours_payload = {
        "appointment_date": check_date.isoformat(),
        "appointment_time": "05:00:00",
        "duration_minutes": 15
    }
    response = client.post("/api/v1/appointments", json=off_hours_payload, headers={"Authorization": f"Bearer {pat_token}"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "OUT_OF_OPERATING_HOURS"
    
    # 5. Doctor overrides off-hours limit -> Success
    staff_payload = {
        "patient_id": p.id,
        "appointment_date": check_date.isoformat(),
        "appointment_time": "05:00:00",
        "duration_minutes": 15,
        "source": "walk_in"
    }
    response = client.post("/api/v1/appointments", json=staff_payload, headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 201

def test_reschedule_and_cancellation(client, db_session):
    pat_user = User(email="pat@test.com", hashed_password="pwd", role=UserRole.PATIENT, full_name="Patient", is_active=True)
    db_session.add(pat_user)
    db_session.commit()
    
    p = Patient(user_id=pat_user.id, full_name="Patient", phone="1234567890", is_active=True)
    db_session.add(p)
    db_session.commit()
    
    pat_token = security.create_access_token(subject=pat_user.id, role="patient")
    
    check_date = date.today() + timedelta(days=2)
    
    # Book
    payload = {
        "appointment_date": check_date.isoformat(),
        "appointment_time": "11:00:00",
        "duration_minutes": 15
    }
    response = client.post("/api/v1/appointments", json=payload, headers={"Authorization": f"Bearer {pat_token}"})
    appt_id = response.json()["id"]
    
    # 1. Reschedule -> Success
    reschedule_payload = {
        "appointment_date": check_date.isoformat(),
        "appointment_time": "11:30:00"
    }
    response = client.put(f"/api/v1/appointments/{appt_id}/reschedule", json=reschedule_payload, headers={"Authorization": f"Bearer {pat_token}"})
    assert response.status_code == 200
    assert response.json()["appointment_time"] == "11:30:00"
    
    # 2. Cancel -> Success
    response = client.put(f"/api/v1/appointments/{appt_id}/cancel", json={"reason": "Not feeling well"}, headers={"Authorization": f"Bearer {pat_token}"})
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"

def test_queue_check_in_and_advancements(client, db_session):
    # Seed Receptionist, Doctor, 2 Patients
    recep = User(email="recep@test.com", hashed_password="pwd", role=UserRole.RECEPTIONIST, full_name="Recep", is_active=True)
    doc = User(email="doc@test.com", hashed_password="pwd", role=UserRole.DOCTOR, full_name="Doc", is_active=True)
    db_session.add_all([recep, doc])
    db_session.commit()
    
    p1 = Patient(full_name="Patient One", phone="1111111111", is_active=True)
    p2 = Patient(full_name="Patient Two", phone="2222222222", is_active=True)
    db_session.add_all([p1, p2])
    db_session.commit()
    
    recep_token = security.create_access_token(subject=recep.id, role="receptionist")
    doc_token = security.create_access_token(subject=doc.id, role="doctor")
    
    # Book 2 appointments for today
    today = date.today()
    a1 = Appointment(patient_id=p1.id, appointment_date=today, appointment_time=time(9, 0), source="receptionist")
    a2 = Appointment(patient_id=p2.id, appointment_date=today, appointment_time=time(9, 15), source="receptionist")
    db_session.add_all([a1, a2])
    db_session.commit()
    
    # 1. Check in Patient 1 -> Generates Token 1
    response = client.put(f"/api/v1/appointments/{a1.id}/check-in", headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 200
    assert response.json()["token_number"] == 1
    t1_id = response.json()["id"]
    
    # 2. Check in Patient 2 -> Generates Token 2 (Auto-increment daily reset test)
    response = client.put(f"/api/v1/appointments/{a2.id}/check-in", headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 200
    assert response.json()["token_number"] == 2
    t2_id = response.json()["id"]
    
    # 3. Retrieve live queue -> Returns both tokens sorted
    response = client.get("/api/v1/queue/today", headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 200
    queue = response.json()
    assert len(queue) == 2
    assert queue[0]["token_number"] == 1
    assert queue[1]["token_number"] == 2
    
    # 4. Doctor advances Token 1 to in_consultation -> Syncs appointment status
    response = client.put(f"/api/v1/queue/{t1_id}/status", json={"status": "in_consultation"}, headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 200
    assert response.json()["status"] == "in_consultation"
    
    # Retrieve appointment 1 to verify sync
    response = client.get(f"/api/v1/appointments/{a1.id}", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.json()["status"] == "in_consultation"
    
    # 5. Doctor marks Token 1 as done -> Syncs appointment status to completed
    response = client.put(f"/api/v1/queue/{t1_id}/status", json={"status": "done"}, headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 200
    
    response = client.get(f"/api/v1/appointments/{a1.id}", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.json()["status"] == "completed"
