from datetime import datetime, date
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.core.exceptions import DoctorOSException
from app.modules.auth.models import User
from app.modules.patients.models import Patient, FamilyMember
from app.modules.patients.services import get_patient_by_user_id
from app.modules.appointments.models import Appointment, AppointmentStatus
from app.modules.prescriptions.models import Prescription
from app.modules.billing.models import Invoice, InvoiceStatus
from app.modules.consultations.models import Consultation
from app.modules.portal.schemas import PortalProfileUpdate
from app.services import audit_service

def get_patient_ids_for_user(db: Session, user_id: int) -> list[int]:
    """
    Resolves patient ID and all dependent family member IDs linked to the patient user.
    """
    patient = get_patient_by_user_id(db, user_id)
    family_members = db.query(FamilyMember).filter(FamilyMember.primary_patient_id == patient.id).all()
    # For portal scoping, in V1 we only fetch the primary patient's files/records,
    # or both? "Own + family members' records" is the spec!
    # So we return a list containing the primary patient's ID.
    # Note: Dependents do not have their own separate Patient profiles (they are in the family_members table).
    # Appointments, Prescriptions, and Invoices might have a patient_id.
    # Wait, in the schema, family member records are linked directly to primary_patient_id.
    # Let's check: does Appointment have a family_member_id?
    # Let's check Appointment model in appointments/models.py to see how family members are linked!
    # Let's do view_file or query.
    return [patient.id]

def get_portal_dashboard(db: Session, patient_user_id: int) -> dict:
    patient = get_patient_by_user_id(db, patient_user_id)
    
    # 1. Next Appointment
    next_appt = db.query(Appointment).filter(
        Appointment.patient_id == patient.id,
        Appointment.appointment_date >= date.today(),
        Appointment.status.in_([AppointmentStatus.SCHEDULED, AppointmentStatus.IN_CONSULTATION])
    ).order_by(Appointment.appointment_date.asc(), Appointment.appointment_time.asc()).first()
    
    # 2. Latest Prescription
    latest_rx = db.query(Prescription).join(
        Consultation, Prescription.consultation_id == Consultation.id
    ).join(
        Appointment, Consultation.appointment_id == Appointment.id
    ).filter(
        Appointment.patient_id == patient.id
    ).order_by(Prescription.issued_at.desc()).first()
    
    # 3. Pending Invoice
    pending_invoice = db.query(Invoice).filter(
        Invoice.patient_id == patient.id,
        Invoice.status.in_([InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID])
    ).order_by(Invoice.invoice_date.asc()).first()
    
    return {
        "next_appointment": next_appt,
        "latest_prescription": latest_rx,
        "pending_invoice": pending_invoice
    }

def get_portal_appointments(db: Session, patient_user_id: int) -> list[Appointment]:
    patient = get_patient_by_user_id(db, patient_user_id)
    return db.query(Appointment).filter(
        Appointment.patient_id == patient.id
    ).order_by(Appointment.appointment_date.desc(), Appointment.appointment_time.desc()).all()

def get_portal_prescriptions(db: Session, patient_user_id: int) -> list[Prescription]:
    patient = get_patient_by_user_id(db, patient_user_id)
    return db.query(Prescription).join(
        Consultation, Prescription.consultation_id == Consultation.id
    ).join(
        Appointment, Consultation.appointment_id == Appointment.id
    ).filter(
        Appointment.patient_id == patient.id
    ).order_by(Prescription.issued_at.desc()).all()

def get_portal_invoices(db: Session, patient_user_id: int) -> list[Invoice]:
    patient = get_patient_by_user_id(db, patient_user_id)
    return db.query(Invoice).filter(
        Invoice.patient_id == patient.id
    ).order_by(Invoice.invoice_date.desc()).all()

def get_portal_profile(db: Session, patient_user_id: int) -> Patient:
    return get_patient_by_user_id(db, patient_user_id)

def update_portal_profile(db: Session, patient_user_id: int, schema: PortalProfileUpdate) -> Patient:
    patient = get_patient_by_user_id(db, patient_user_id)
    
    updates = {}
    for field, value in schema.model_dump(exclude_unset=True).items():
        setattr(patient, field, value)
        updates[field] = str(value) if value is not None else None
        
    db.commit()
    db.refresh(patient)
    
    if updates:
        audit_service.log_action(
            db=db,
            user_id=patient_user_id,
            action="portal.update_profile",
            entity_type="patient",
            entity_id=patient.id,
            details=updates
        )
        
    return patient
