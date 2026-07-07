from datetime import datetime
from sqlalchemy.orm import Session

from app.core.exceptions import DoctorOSException
from app.modules.auth.models import User, UserRole
from app.modules.appointments.models import Appointment, AppointmentStatus, QueueToken, QueueTokenStatus
from app.modules.appointments.services import get_appointment_by_id
from app.modules.patients.models import Patient
from app.modules.patients.services import get_patient_by_id, get_patient_by_user_id
from app.modules.consultations.models import (
    Consultation, ConsultationStatus, Diagnosis,
    LabTestRecommendation, RadiologyRecommendation, RecommendationStatus,
    MedicalHistory, MedicalHistoryCategory, VisitTimelineEvent, VisitTimelineEventType
)
from app.modules.consultations.schemas import (
    ConsultationUpdate, DiagnosisCreate, LabTestCreate, RadiologyCreate, MedicalHistoryCreate
)
from app.services import audit_service

def start_consultation(db: Session, doctor_id: int, appointment_id: int) -> Consultation:
    # 1. Fetch appointment (staff bypass role check)
    dummy_staff = User(id=doctor_id, role=UserRole.DOCTOR)
    appt = get_appointment_by_id(db, dummy_staff, appointment_id)
    
    if appt.status in (AppointmentStatus.COMPLETED, AppointmentStatus.CANCELLED):
        raise DoctorOSException(
            code="INVALID_STATE",
            message=f"Cannot start a consultation for a {appt.status.value} appointment.",
            status_code=400
        )
        
    # 2. Check if consultation already exists
    existing = db.query(Consultation).filter(Consultation.appointment_id == appointment_id).first()
    if existing:
        return existing
        
    # 3. Resolve Patient and auto-populate baseline physical metrics (height & weight)
    patient = appt.patient
    height_def = patient.height_cm
    weight_def = patient.weight_kg
    
    # 4. Create Consultation
    consultation = Consultation(
        appointment_id=appointment_id,
        doctor_user_id=doctor_id,
        started_at=datetime.utcnow(),
        status=ConsultationStatus.IN_PROGRESS,
        vitals_height=height_def,
        vitals_weight=weight_def
    )
    
    # 5. Advance states
    appt.status = AppointmentStatus.IN_CONSULTATION
    if appt.queue_token:
        appt.queue_token.status = QueueTokenStatus.IN_CONSULTATION
        
    # Create auto timeline event for start
    timeline_start = VisitTimelineEvent(
        patient_id=appt.patient_id,
        event_type=VisitTimelineEventType.CONSULTATION,
        reference_id=appointment_id,  # Link to appointment/consultation context
        event_date=datetime.utcnow(),
        summary=f"Consultation started with Dr. Anoop Sharma."
    )
    db.add(timeline_start)
    
    db.add(consultation)
    db.commit()
    db.refresh(consultation)
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="consultation.start",
        entity_type="consultation",
        entity_id=consultation.id,
        details={"appointment_id": appointment_id}
    )
    
    return consultation

def get_consultation_by_id(db: Session, acting_user: User, consultation_id: int) -> Consultation:
    consultation = db.query(Consultation).filter(Consultation.id == consultation_id).first()
    if not consultation:
        raise DoctorOSException(
            code="CONSULTATION_NOT_FOUND",
            message=f"Consultation with ID {consultation_id} not found.",
            status_code=404
        )
        
    # Patient role isolation check (R-SEC-01)
    appt = consultation.appointment
    if acting_user.role == UserRole.PATIENT:
        patient = get_patient_by_user_id(db, acting_user.id)
        if appt.patient_id != patient.id:
            raise DoctorOSException(
                code="FORBIDDEN",
                message="Access denied: patient data isolation check failed.",
                status_code=403
            )
            
    # Inject patient demographics summary helper values for Pydantic serialization
    consultation.patient_blood_group = appt.patient.blood_group
    consultation.patient_known_allergies = appt.patient.known_allergies
    
    return consultation

def update_consultation(db: Session, doctor_id: int, consultation_id: int, schema: ConsultationUpdate) -> Consultation:
    dummy_staff = User(id=doctor_id, role=UserRole.DOCTOR)
    consultation = get_consultation_by_id(db, dummy_staff, consultation_id)
    
    if consultation.status == ConsultationStatus.COMPLETED:
        raise DoctorOSException(
            code="CONSULTATION_LOCKED",
            message="Cannot update a completed consultation.",
            status_code=400
        )
        
    updates = {}
    for field, value in schema.model_dump(exclude_unset=True).items():
        setattr(consultation, field, value)
        updates[field] = value
        
    db.commit()
    db.refresh(consultation)
    
    if updates:
        audit_service.log_action(
            db=db,
            user_id=doctor_id,
            action="consultation.update",
            entity_type="consultation",
            entity_id=consultation_id,
            details=updates
        )
        
    return consultation

# ----------------- Diagnoses CRUD -----------------

def add_diagnosis(db: Session, doctor_id: int, consultation_id: int, schema: DiagnosisCreate) -> Diagnosis:
    dummy_staff = User(id=doctor_id, role=UserRole.DOCTOR)
    consultation = get_consultation_by_id(db, dummy_staff, consultation_id)
    
    if consultation.status == ConsultationStatus.COMPLETED:
        raise DoctorOSException(
            code="CONSULTATION_LOCKED",
            message="Cannot add diagnoses to a completed consultation.",
            status_code=400
        )
        
    # If primary diagnosis is requested, reset other primaries for this consultation
    if schema.is_primary:
        db.query(Diagnosis).filter(
            Diagnosis.consultation_id == consultation_id,
            Diagnosis.is_primary == True
        ).update({"is_primary": False})
        
    diag = Diagnosis(
        consultation_id=consultation_id,
        diagnosis_text=schema.diagnosis_text,
        icd_code=schema.icd_code,
        is_primary=schema.is_primary
    )
    db.add(diag)
    db.commit()
    db.refresh(diag)
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="diagnosis.create",
        entity_type="diagnosis",
        entity_id=diag.id,
        details={"text": diag.diagnosis_text, "is_primary": diag.is_primary}
    )
    
    return diag

def delete_diagnosis(db: Session, doctor_id: int, consultation_id: int, diag_id: int) -> None:
    dummy_staff = User(id=doctor_id, role=UserRole.DOCTOR)
    consultation = get_consultation_by_id(db, dummy_staff, consultation_id)
    
    if consultation.status == ConsultationStatus.COMPLETED:
        raise DoctorOSException(
            code="CONSULTATION_LOCKED",
            message="Cannot remove diagnoses from a completed consultation.",
            status_code=400
        )
        
    diag = db.query(Diagnosis).filter(Diagnosis.id == diag_id, Diagnosis.consultation_id == consultation_id).first()
    if not diag:
        raise DoctorOSException(
            code="DIAGNOSIS_NOT_FOUND",
            message="Diagnosis record not found.",
            status_code=404
        )
        
    db.delete(diag)
    db.commit()
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="diagnosis.delete",
        entity_type="diagnosis",
        entity_id=diag_id,
        details={"consultation_id": consultation_id}
    )

# ----------------- Recommendations CRUD -----------------

def add_lab_recommendation(db: Session, doctor_id: int, consultation_id: int, schema: LabTestCreate) -> LabTestRecommendation:
    dummy_staff = User(id=doctor_id, role=UserRole.DOCTOR)
    consultation = get_consultation_by_id(db, dummy_staff, consultation_id)
    if consultation.status == ConsultationStatus.COMPLETED:
        raise DoctorOSException(
            code="CONSULTATION_LOCKED",
            message="Cannot modify completed consultation recommendations.",
            status_code=400
        )
        
    rec = LabTestRecommendation(
        consultation_id=consultation_id,
        test_name=schema.test_name,
        notes=schema.notes
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec

def add_radiology_recommendation(db: Session, doctor_id: int, consultation_id: int, schema: RadiologyCreate) -> RadiologyRecommendation:
    dummy_staff = User(id=doctor_id, role=UserRole.DOCTOR)
    consultation = get_consultation_by_id(db, dummy_staff, consultation_id)
    if consultation.status == ConsultationStatus.COMPLETED:
        raise DoctorOSException(
            code="CONSULTATION_LOCKED",
            message="Cannot modify completed consultation recommendations.",
            status_code=400
        )
        
    rec = RadiologyRecommendation(
        consultation_id=consultation_id,
        study_name=schema.study_name,
        notes=schema.notes
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec

# ----------------- Complete Consultation -----------------

def complete_consultation(db: Session, doctor_id: int, consultation_id: int) -> Consultation:
    dummy_staff = User(id=doctor_id, role=UserRole.DOCTOR)
    consultation = get_consultation_by_id(db, dummy_staff, consultation_id)
    
    if consultation.status == ConsultationStatus.COMPLETED:
        return consultation
        
    # Enforce R-CONS-02: Must have at least one diagnosis
    diag_count = db.query(Diagnosis).filter(Diagnosis.consultation_id == consultation_id).count()
    if diag_count == 0:
        raise DoctorOSException(
            code="DIAGNOSIS_REQUIRED",
            message="Cannot complete consultation: At least one diagnosis is required to close clinical sessions.",
            status_code=400
        )
        
    # Fetch primary diagnosis for timeline event summary
    primary_diag = db.query(Diagnosis).filter(
        Diagnosis.consultation_id == consultation_id,
        Diagnosis.is_primary == True
    ).first()
    if not primary_diag:
        # Fallback to first diagnosis if no primary specified
        primary_diag = db.query(Diagnosis).filter(Diagnosis.consultation_id == consultation_id).first()
        
    summary_text = f"Consultation completed by Dr. Anoop Sharma. Diagnosis: {primary_diag.diagnosis_text}."
    
    # Update statuses
    consultation.status = ConsultationStatus.COMPLETED
    consultation.completed_at = datetime.utcnow()
    
    appt = consultation.appointment
    appt.status = AppointmentStatus.COMPLETED
    if appt.queue_token:
        appt.queue_token.status = QueueTokenStatus.DONE
        
    # Auto-generate VisitTimelineEvent (polymorphic log)
    timeline_event = VisitTimelineEvent(
        patient_id=appt.patient_id,
        event_type=VisitTimelineEventType.CONSULTATION,
        reference_id=consultation_id,
        event_date=datetime.utcnow(),
        summary=summary_text
    )
    db.add(timeline_event)
    db.commit()
    db.refresh(consultation)
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="consultation.complete",
        entity_type="consultation",
        entity_id=consultation_id,
        details={"summary": summary_text}
    )
    
    return consultation

# ----------------- Medical History & Timeline -----------------

def add_medical_history(db: Session, doctor_id: int, patient_id: int, schema: MedicalHistoryCreate) -> MedicalHistory:
    # Verify patient exists
    get_patient_by_id(db, patient_id)
    
    history_entry = MedicalHistory(
        patient_id=patient_id,
        condition=schema.condition,
        category=schema.category,
        notes=schema.notes,
        recorded_by_user_id=doctor_id,
        recorded_at=datetime.utcnow()
    )
    db.add(history_entry)
    db.commit()
    db.refresh(history_entry)
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="medical_history.add",
        entity_type="medical_history",
        entity_id=history_entry.id,
        details={"category": history_entry.category.value, "condition": history_entry.condition}
    )
    
    return history_entry

def get_clinical_history(db: Session, acting_user: User, patient_id: int) -> dict:
    """
    Returns timeline events and medical history list. Scopes data isolation.
    """
    if acting_user.role == UserRole.PATIENT:
        patient = get_patient_by_user_id(db, acting_user.id)
        if patient.id != patient_id:
            raise DoctorOSException(
                code="FORBIDDEN",
                message="Access denied: patient data isolation check failed.",
                status_code=403
            )
            
    timeline = db.query(VisitTimelineEvent).filter(
        VisitTimelineEvent.patient_id == patient_id
    ).order_by(VisitTimelineEvent.event_date.desc()).all()
    
    history = db.query(MedicalHistory).filter(
        MedicalHistory.patient_id == patient_id
    ).order_by(MedicalHistory.recorded_at.desc()).all()
    
    return {
        "timeline": timeline,
        "medical_history": history
    }
