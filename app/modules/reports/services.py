from datetime import date
from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.exceptions import DoctorOSException
from app.modules.appointments.models import Appointment
from app.modules.patients.models import Patient
from app.modules.patients.services import get_patient_by_id
from app.modules.consultations.models import Consultation
from app.modules.prescriptions.models import Prescription, PrescriptionItem
from app.modules.billing.models import Invoice, InvoiceStatus

def get_appointments_summary(db: Session, start_date: date, end_date: date) -> dict:
    """
    Groups and counts appointments by status within a date range.
    """
    results = db.query(
        Appointment.status,
        func.count(Appointment.id)
    ).filter(
        Appointment.appointment_date >= start_date,
        Appointment.appointment_date <= end_date
    ).group_by(Appointment.status).all()
    
    summary = {status.value: count for status, count in results}
    return {"summary": summary}

def get_revenue_summary(db: Session, start_date: date, end_date: date) -> dict:
    """
    Computes total billed, total collected, and outstanding balance from issued, paid, or partially paid invoices.
    """
    invoices = db.query(Invoice).filter(
        Invoice.invoice_date >= start_date,
        Invoice.invoice_date <= end_date,
        Invoice.status.in_([InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID])
    ).all()
    
    total_billed = Decimal("0.00")
    total_collected = Decimal("0.00")
    
    for inv in invoices:
        total_billed += inv.total
        total_collected += inv.amount_paid
        
    outstanding = total_billed - total_collected
    
    return {
        "total_billed": total_billed,
        "total_collected": total_collected,
        "outstanding_balance": outstanding
    }

def get_patient_visit_history(db: Session, patient_id: int) -> dict:
    """
    Compiles a detailed, longitudinal clinical history report for a single patient. Doctor only.
    """
    patient = get_patient_by_id(db, patient_id)
    
    # Fetch all consultations for this patient
    consultations = db.query(Consultation).join(
        Appointment, Consultation.appointment_id == Appointment.id
    ).filter(
        Appointment.patient_id == patient_id
    ).order_by(Consultation.started_at.desc()).all()
    
    visits = []
    for c in consultations:
        primary_diag = None
        other_diags = []
        for d in c.diagnoses:
            if d.is_primary:
                primary_diag = d.diagnosis_text
            else:
                other_diags.append(d.diagnosis_text)
                
        # Resolve medicines
        med_items = []
        rx = db.query(Prescription).filter(Prescription.consultation_id == c.id).first()
        if rx:
            for item in rx.items:
                med_items.append({
                    "name": item.medicine.name,
                    "form": item.medicine.form.value,
                    "dosage": item.dosage,
                    "duration_days": item.duration_days
                })
                
        # Resolve invoice
        invoice = db.query(Invoice).filter(Invoice.consultation_id == c.id).first()
        invoice_id = invoice.id if invoice else None
        
        visits.append({
            "consultation_id": c.id,
            "prescription_id": rx.id if rx else None,
            "invoice_id": invoice_id,
            "visit_date": c.started_at.date(),
            "chief_complaint": c.chief_complaint,
            "vitals_bp": c.vitals_bp,
            "vitals_temperature": c.vitals_temperature,
            "vitals_weight": c.vitals_weight,
            "vitals_height": c.vitals_height,
            "clinical_notes": c.clinical_notes,
            "primary_diagnosis": primary_diag,
            "other_diagnoses": other_diags,
            "medicines": med_items,
            "lab_recommendations": [r.test_name for r in c.lab_recommendations],
            "radiology_recommendations": [r.study_name for r in c.radiology_recommendations]
        })
        
    return {
        "patient_id": patient.id,
        "patient_name": patient.full_name,
        "blood_group": patient.blood_group,
        "known_allergies": patient.known_allergies,
        "visits": visits
    }
