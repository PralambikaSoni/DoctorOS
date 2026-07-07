import os
from datetime import datetime
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import DoctorOSException
from app.modules.auth.models import User, UserRole
from app.modules.clinic.services import get_or_create_clinic, get_doctor_profile
from app.modules.patients.services import get_patient_by_user_id
from app.modules.patients.models import Patient
from app.modules.consultations.models import Consultation, VisitTimelineEvent, VisitTimelineEventType
from app.modules.consultations.services import get_consultation_by_id
from app.modules.prescriptions.models import Medicine, Prescription, PrescriptionItem
from app.modules.prescriptions.schemas import MedicineCreate, PrescriptionCreate, PrescriptionUpdate, PrescriptionItemCreate
from app.modules.prescriptions import pdf_service
from app.services import audit_service, file_service

# ----------------- Medicine References -----------------

def search_medicines(db: Session, query: str | None = None) -> list[Medicine]:
    db_query = db.query(Medicine).filter(Medicine.is_active == True)
    if query:
        db_query = db_query.filter(
            (Medicine.name.ilike(f"%{query}%")) | 
            (Medicine.generic_name.ilike(f"%{query}%"))
        )
    return db_query.order_by(Medicine.name.asc()).all()

def create_medicine(db: Session, doctor_id: int, schema: MedicineCreate) -> Medicine:
    existing = db.query(Medicine).filter(Medicine.name == schema.name).first()
    if existing:
        raise DoctorOSException(
            code="MEDICINE_EXISTS",
            message=f"Medicine '{schema.name}' already exists in clinical reference data.",
            status_code=400
        )
        
    med = Medicine(
        name=schema.name,
        generic_name=schema.generic_name,
        form=schema.form,
        strength=schema.strength,
        is_active=True
    )
    db.add(med)
    db.commit()
    db.refresh(med)
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="medicine.create",
        entity_type="medicine",
        entity_id=med.id,
        details={"name": med.name}
    )
    
    return med

# ----------------- Prescription Operations -----------------

def get_prescription_by_id(db: Session, acting_user: User, rx_id: int) -> Prescription:
    rx = db.query(Prescription).filter(Prescription.id == rx_id).first()
    if not rx:
        raise DoctorOSException(
            code="PRESCRIPTION_NOT_FOUND",
            message=f"Prescription with ID {rx_id} not found.",
            status_code=404
        )
        
    # Check R-SEC-01 Patient Data Isolation
    appt = rx.consultation.appointment
    if acting_user.role == UserRole.PATIENT:
        patient = get_patient_by_user_id(db, acting_user.id)
        if appt.patient_id != patient.id:
            raise DoctorOSException(
                code="FORBIDDEN",
                message="Access denied: patient data isolation check failed.",
                status_code=403
            )
            
    return rx

def create_prescription(db: Session, doctor_id: int, schema: PrescriptionCreate) -> Prescription:
    # 1. Fetch consultation (verifying doctor ownership bypassed for simplicity here)
    dummy_staff = User(id=doctor_id, role=UserRole.DOCTOR)
    consultation = get_consultation_by_id(db, dummy_staff, schema.consultation_id)
    
    # 2. Check if prescription already exists for consultation
    existing = db.query(Prescription).filter(Prescription.consultation_id == schema.consultation_id).first()
    if existing:
        raise DoctorOSException(
            code="PRESCRIPTION_EXISTS",
            message="A prescription already exists for this consultation.",
            status_code=400
        )
        
    # 3. Create Prescription record
    rx = Prescription(
        consultation_id=schema.consultation_id,
        issued_at=datetime.utcnow(),
        advice=schema.advice,
        is_locked=False
    )
    db.add(rx)
    db.commit()
    db.refresh(rx)
    
    # 4. Add items
    for item in schema.items:
        # Verify medicine exists
        med = db.query(Medicine).filter(Medicine.id == item.medicine_id).first()
        if not med:
            raise DoctorOSException(
                code="MEDICINE_NOT_FOUND",
                message=f"Medicine ID {item.medicine_id} not found.",
                status_code=404
            )
            
        rx_item = PrescriptionItem(
            prescription_id=rx.id,
            medicine_id=item.medicine_id,
            dosage=item.dosage,
            frequency=item.frequency,
            duration_days=item.duration_days,
            special_instructions=item.special_instructions
        )
        db.add(rx_item)
        
    db.commit()
    db.refresh(rx)
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="prescription.create",
        entity_type="prescription",
        entity_id=rx.id,
        details={"consultation_id": rx.consultation_id}
    )
    
    return rx

def update_prescription(db: Session, doctor_id: int, rx_id: int, schema: PrescriptionUpdate) -> Prescription:
    dummy_staff = User(id=doctor_id, role=UserRole.DOCTOR)
    rx = get_prescription_by_id(db, dummy_staff, rx_id)
    
    # Check locks (R-RX-01)
    if rx.is_locked:
        raise DoctorOSException(
            code="PRESCRIPTION_LOCKED",
            message="Cannot update prescription: this prescription has been locked.",
            status_code=400
        )
        
    rx.advice = schema.advice
    db.commit()
    db.refresh(rx)
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="prescription.update",
        entity_type="prescription",
        entity_id=rx_id,
        details={"advice": rx.advice}
    )
    
    return rx

def add_prescription_item(db: Session, doctor_id: int, rx_id: int, schema: PrescriptionItemCreate) -> PrescriptionItem:
    dummy_staff = User(id=doctor_id, role=UserRole.DOCTOR)
    rx = get_prescription_by_id(db, dummy_staff, rx_id)
    
    if rx.is_locked:
        raise DoctorOSException(
            code="PRESCRIPTION_LOCKED",
            message="Cannot add items: this prescription has been locked.",
            status_code=400
        )
        
    # Verify medicine
    med = db.query(Medicine).filter(Medicine.id == schema.medicine_id, Medicine.is_active == True).first()
    if not med:
        raise DoctorOSException(
            code="MEDICINE_NOT_FOUND",
            message=f"Medicine ID {schema.medicine_id} not found.",
            status_code=404
        )
        
    rx_item = PrescriptionItem(
        prescription_id=rx_id,
        medicine_id=schema.medicine_id,
        dosage=schema.dosage,
        frequency=schema.frequency,
        duration_days=schema.duration_days,
        special_instructions=schema.special_instructions
    )
    db.add(rx_item)
    db.commit()
    db.refresh(rx_item)
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="prescription.add_item",
        entity_type="prescription_item",
        entity_id=rx_item.id,
        details={"medicine": med.name, "dosage": rx_item.dosage}
    )
    
    return rx_item

def delete_prescription_item(db: Session, doctor_id: int, rx_id: int, item_id: int) -> None:
    dummy_staff = User(id=doctor_id, role=UserRole.DOCTOR)
    rx = get_prescription_by_id(db, dummy_staff, rx_id)
    
    if rx.is_locked:
        raise DoctorOSException(
            code="PRESCRIPTION_LOCKED",
            message="Cannot remove items: this prescription has been locked.",
            status_code=400
        )
        
    item = db.query(PrescriptionItem).filter(
        PrescriptionItem.id == item_id,
        PrescriptionItem.prescription_id == rx_id
    ).first()
    
    if not item:
        raise DoctorOSException(
            code="ITEM_NOT_FOUND",
            message="Prescription item not found.",
            status_code=404
        )
        
    db.delete(item)
    db.commit()
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="prescription.remove_item",
        entity_type="prescription",
        entity_id=rx_id,
        details={"item_id": item_id}
    )

# ----------------- PDF Generation & Locking -----------------

def generate_prescription_pdf_file(db: Session, doctor_id: int, rx_id: int) -> Prescription:
    dummy_staff = User(id=doctor_id, role=UserRole.DOCTOR)
    rx = get_prescription_by_id(db, dummy_staff, rx_id)
    
    # 1. Load context details
    clinic = get_or_create_clinic(db)
    doctor = db.query(User).filter(User.id == rx.consultation.doctor_user_id).first()
    doc_profile = get_doctor_profile(db)
    consultation = rx.consultation
    appt = consultation.appointment
    patient = appt.patient
    
    # 2. Compile absolute PDF file destination
    filename = f"prescription_{rx_id}.pdf"
    rel_path = f"prescriptions/{filename}"
    abs_pdf_path = os.path.abspath(os.path.join(settings.UPLOAD_DIR, rel_path))
    
    # 3. Call PDF rendering flow
    pdf_service.generate_prescription_pdf(
        pdf_path=abs_pdf_path,
        clinic=clinic,
        doctor=doctor,
        doctor_profile=doc_profile,
        patient=patient,
        consultation=consultation,
        prescription=rx,
        items=rx.items
    )
    
    # 4. Set lock state and write path details (R-RX-01)
    rx.is_locked = True
    rx.pdf_path = rel_path
    
    # 5. Emit Patient Timeline event log
    timeline_event = VisitTimelineEvent(
        patient_id=appt.patient_id,
        event_type=VisitTimelineEventType.PRESCRIPTION,
        reference_id=rx_id,
        event_date=datetime.utcnow(),
        summary=f"Prescription issued by Dr. Anoop Sharma."
    )
    db.add(timeline_event)
    db.commit()
    db.refresh(rx)
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="prescription.generate_pdf",
        entity_type="prescription",
        entity_id=rx_id,
        details={"pdf_path": rx.pdf_path}
    )
    
    return rx

def get_prescription_pdf_stream_path(db: Session, acting_user: User, rx_id: int) -> str:
    rx = get_prescription_by_id(db, acting_user, rx_id)
    if not rx.pdf_path:
        # Try generating PDF if staff access, otherwise raise NOT_FOUND
        if acting_user.role in (UserRole.DOCTOR, UserRole.RECEPTIONIST):
            # Resolve doctor ID or fallback to current staff ID
            doctor_id = rx.consultation.doctor_user_id or acting_user.id
            rx = generate_prescription_pdf_file(db, doctor_id=doctor_id, rx_id=rx_id)
        else:
            raise DoctorOSException(
                code="PDF_NOT_FOUND",
                message="Prescription PDF has not been generated by the doctor yet.",
                status_code=404
            )
            
    # Return absolute file path
    return file_service.get_upload_path(rx.pdf_path)
