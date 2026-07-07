import pytest
from decimal import Decimal
from datetime import date, time
from app.core import security
from app.modules.auth.models import User, UserRole
from app.modules.patients.models import Patient
from app.modules.appointments.models import Appointment, AppointmentStatus
from app.modules.consultations.models import Consultation, Diagnosis
from app.modules.prescriptions.models import Medicine, Prescription, PrescriptionItem
from app.modules.billing.models import Invoice, InvoiceStatus

def test_appointments_and_revenue_summaries(client, db_session):
    # Seed Doctor, Receptionist, Patient
    doc = User(email="doc@test.com", hashed_password="pwd", role=UserRole.DOCTOR, full_name="Dr. Anoop Sharma", is_active=True)
    recep = User(email="recep@test.com", hashed_password="pwd", role=UserRole.RECEPTIONIST, full_name="Recep", is_active=True)
    db_session.add_all([doc, recep])
    db_session.commit()
    
    p = Patient(full_name="Alice Smith", phone="1234567890", is_active=True)
    db_session.add(p)
    db_session.commit()
    
    # 1. Seed appointments
    today = date.today()
    a1 = Appointment(patient_id=p.id, appointment_date=today, appointment_time=time(9, 0), source="receptionist", status=AppointmentStatus.COMPLETED)
    a2 = Appointment(patient_id=p.id, appointment_date=today, appointment_time=time(10, 0), source="receptionist", status=AppointmentStatus.CANCELLED)
    db_session.add_all([a1, a2])
    db_session.commit()
    
    # 2. Seed invoices
    i1 = Invoice(patient_id=p.id, invoice_number="INV-2026-999001", invoice_date=today, subtotal=Decimal("500.00"), total=Decimal("500.00"), amount_paid=Decimal("500.00"), status=InvoiceStatus.PAID)
    i2 = Invoice(patient_id=p.id, invoice_number="INV-2026-999002", invoice_date=today, subtotal=Decimal("1000.00"), total=Decimal("1000.00"), amount_paid=Decimal("300.00"), status=InvoiceStatus.PARTIALLY_PAID)
    db_session.add_all([i1, i2])
    db_session.commit()
    
    doc_token = security.create_access_token(subject=doc.id, role="doctor")
    recep_token = security.create_access_token(subject=recep.id, role="receptionist")
    
    # 3. Query Appointments Summary
    response = client.get(f"/api/v1/reports/appointments-summary?start_date={today.isoformat()}&end_date={today.isoformat()}", headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 200
    summary = response.json()["summary"]
    assert summary.get("completed") == 1
    assert summary.get("cancelled") == 1
    
    # 4. Query Revenue Summary
    response = client.get(f"/api/v1/reports/revenue-summary?start_date={today.isoformat()}&end_date={today.isoformat()}", headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 200
    rev = response.json()
    assert float(rev["total_billed"]) == 1500.0
    assert float(rev["total_collected"]) == 800.0
    assert float(rev["outstanding_balance"]) == 700.0

def test_longitudinal_clinical_history_isolation(client, db_session):
    doc = User(email="doc2@test.com", hashed_password="pwd", role=UserRole.DOCTOR, full_name="Dr. Anoop Sharma", is_active=True)
    recep = User(email="recep2@test.com", hashed_password="pwd", role=UserRole.RECEPTIONIST, full_name="Recep", is_active=True)
    db_session.add_all([doc, recep])
    db_session.commit()
    
    p = Patient(full_name="Alice Smith", phone="1234567890", is_active=True)
    db_session.add(p)
    db_session.commit()
    
    today = date.today()
    appt = Appointment(patient_id=p.id, appointment_date=today, appointment_time=time(9, 0), source="receptionist", status=AppointmentStatus.COMPLETED)
    db_session.add(appt)
    db_session.commit()
    
    consult = Consultation(appointment_id=appt.id, doctor_user_id=doc.id, chief_complaint="Headache", status="completed")
    db_session.add(consult)
    db_session.commit()
    
    diag = Diagnosis(consultation_id=consult.id, diagnosis_text="Migraine", is_primary=True)
    db_session.add(diag)
    db_session.commit()
    
    doc_token = security.create_access_token(subject=doc.id, role="doctor")
    recep_token = security.create_access_token(subject=recep.id, role="receptionist")
    
    # 1. Doctor retrieves history -> Success
    response = client.get(f"/api/v1/reports/patient-visit-history?patient_id={p.id}", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 200
    history = response.json()
    assert history["patient_name"] == "Alice Smith"
    assert len(history["visits"]) == 1
    assert history["visits"][0]["chief_complaint"] == "Headache"
    assert history["visits"][0]["primary_diagnosis"] == "Migraine"
    
    # 2. Receptionist retrieves history (R-REP-01 Doctor-only block) -> Fails with 403
    response = client.get(f"/api/v1/reports/patient-visit-history?patient_id={p.id}", headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 403
