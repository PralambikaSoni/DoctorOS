from datetime import date, time, datetime, timedelta
from sqlalchemy.orm import Session
from app.core.exceptions import DoctorOSException
from app.modules.auth.models import User, UserRole
from app.modules.clinic.services import get_or_create_clinic
from app.modules.patients.services import get_patient_by_user_id, get_patient_by_id, get_family_member_by_id
from app.modules.appointments.models import Appointment, AppointmentStatus, AppointmentSource, AppointmentSubjectType, QueueToken, QueueTokenStatus
from app.modules.appointments.schemas import AppointmentCreate, AppointmentReschedule, QueueTokenStatusUpdate
from app.services import audit_service

def list_appointments(db: Session, acting_user: User, appt_date: date | None = None, status: AppointmentStatus | None = None):
    """
    Lists appointments.
    - Staff (Doctor/Receptionist) can query all, filtered optionally by date or status.
    - Patients must use list_patient_appointments.
    """
    query = db.query(Appointment)
    if appt_date:
        query = query.filter(Appointment.appointment_date == appt_date)
    if status:
        query = query.filter(Appointment.status == status)
    return query.order_by(Appointment.appointment_date.asc(), Appointment.appointment_time.asc()).all()

def list_patient_appointments(db: Session, patient_user_id: int):
    """
    Retrieves all appointments for the primary patient account and their registered family members.
    Implements R-SEC-01 Patient Data Isolation.
    """
    patient = get_patient_by_user_id(db, patient_user_id)
    return db.query(Appointment).filter(
        Appointment.patient_id == patient.id
    ).order_by(Appointment.appointment_date.desc(), Appointment.appointment_time.desc()).all()

def get_appointment_by_id(db: Session, acting_user: User, appt_id: int) -> Appointment:
    appt = db.query(Appointment).filter(Appointment.id == appt_id).first()
    if not appt:
        raise DoctorOSException(
            code="APPOINTMENT_NOT_FOUND",
            message=f"Appointment with ID {appt_id} not found.",
            status_code=404
        )
        
    # Patient role isolation check (R-SEC-01)
    if acting_user.role == UserRole.PATIENT:
        patient = get_patient_by_user_id(db, acting_user.id)
        if appt.patient_id != patient.id:
            raise DoctorOSException(
                code="FORBIDDEN",
                message="Access denied: you do not own this appointment.",
                status_code=403
            )
            
    return appt

def get_available_slots(db: Session, check_date: date) -> list[str]:
    """
    Generates 15-minute slot times based on clinic hours, excluding overlapping active bookings.
    """
    clinic = get_or_create_clinic(db)
    
    # 1. Resolve clinic operational hours (default to 09:00 - 17:00 if not set)
    start_time = clinic.opening_time or time(9, 0)
    end_time = clinic.closing_time or time(17, 0)
    
    # 2. Query all active (non-cancelled) bookings for this date
    bookings = db.query(Appointment).filter(
        Appointment.appointment_date == check_date,
        Appointment.status != AppointmentStatus.CANCELLED
    ).all()
    
    # 3. Generate slots
    available = []
    current_dt = datetime.combine(check_date, start_time)
    end_dt = datetime.combine(check_date, end_time)
    
    while current_dt + timedelta(minutes=15) <= end_dt:
        slot_start = current_dt
        slot_end = current_dt + timedelta(minutes=15)
        
        # Check overlaps
        overlap = False
        for b in bookings:
            b_start = datetime.combine(check_date, b.appointment_time)
            b_end = b_start + timedelta(minutes=b.duration_minutes)
            
            # Standard interval intersection check
            if b_start < slot_end and b_end > slot_start:
                overlap = True
                break
                
        if not overlap:
            available.append(slot_start.time().strftime("%H:%M"))
            
        current_dt += timedelta(minutes=15)
        
    return available

def book_appointment(db: Session, acting_user: User, schema: AppointmentCreate) -> Appointment:
    # 1. Resolve patient scope (R-SEC-01)
    if acting_user.role == UserRole.PATIENT:
        patient = get_patient_by_user_id(db, acting_user.id)
        schema.patient_id = patient.id
        schema.source = AppointmentSource.PATIENT_PORTAL
    else:
        if not schema.patient_id:
            raise DoctorOSException(
                code="PATIENT_REQUIRED",
                message="patient_id is required for staff booking.",
                status_code=400
            )
        patient = get_patient_by_id(db, schema.patient_id)
        
    # 2. Check family member ownership if subject_type=family_member
    if schema.subject_type == AppointmentSubjectType.FAMILY_MEMBER:
        if not schema.family_member_id:
            raise DoctorOSException(
                code="FAMILY_MEMBER_REQUIRED",
                message="family_member_id must be provided when subject_type is family_member.",
                status_code=400
            )
        # Verify ownership
        get_family_member_by_id(db, acting_user, patient.id, schema.family_member_id)
        
    # 3. Booking Window Check (R-APPT-02)
    # Patients cannot book historical dates/times, and must be in clinic hours
    clinic = get_or_create_clinic(db)
    clinic_start = clinic.opening_time or time(9, 0)
    clinic_end = clinic.closing_time or time(17, 0)
    
    if acting_user.role == UserRole.PATIENT:
        # Check if booking is in the past
        now = datetime.now() # local time
        booking_dt = datetime.combine(schema.appointment_date, schema.appointment_time)
        if booking_dt < now:
            raise DoctorOSException(
                code="INVALID_BOOKING_TIME",
                message="Cannot schedule appointments in the past.",
                status_code=400
            )
        # Check operating hours
        if schema.appointment_time < clinic_start or schema.appointment_time > clinic_end:
            raise DoctorOSException(
                code="OUT_OF_OPERATING_HOURS",
                message=f"Patients can only book within clinic hours: {clinic_start.strftime('%H:%M')} - {clinic_end.strftime('%H:%M')}.",
                status_code=400
            )
            
    # 4. Overlap Check (R-APPT-01)
    new_start = datetime.combine(schema.appointment_date, schema.appointment_time)
    new_end = new_start + timedelta(minutes=schema.duration_minutes)
    
    overlapping = db.query(Appointment).filter(
        Appointment.appointment_date == schema.appointment_date,
        Appointment.status != AppointmentStatus.CANCELLED
    ).all()
    
    for appt in overlapping:
        appt_start = datetime.combine(appt.appointment_date, appt.appointment_time)
        appt_end = appt_start + timedelta(minutes=appt.duration_minutes)
        if appt_start < new_end and appt_end > new_start:
            raise DoctorOSException(
                code="APPOINTMENT_OVERLAP",
                message=f"The requested slot {schema.appointment_time.strftime('%H:%M')} overlaps with another scheduled consultation.",
                status_code=400
            )
            
    # 5. Create
    appt = Appointment(
        patient_id=patient.id,
        subject_type=schema.subject_type,
        family_member_id=schema.family_member_id if schema.subject_type == AppointmentSubjectType.FAMILY_MEMBER else None,
        appointment_date=schema.appointment_date,
        appointment_time=schema.appointment_time,
        duration_minutes=schema.duration_minutes,
        status=AppointmentStatus.SCHEDULED,
        source=schema.source,
        reason_for_visit=schema.reason_for_visit,
        created_by_user_id=acting_user.id
    )
    db.add(appt)
    db.commit()
    db.refresh(appt)
    
    audit_service.log_action(
        db=db,
        user_id=acting_user.id,
        action="appointment.create",
        entity_type="appointment",
        entity_id=appt.id,
        details={"date": str(appt.appointment_date), "time": str(appt.appointment_time)}
    )
    
    return appt

def reschedule_appointment(db: Session, acting_user: User, appt_id: int, schema: AppointmentReschedule) -> Appointment:
    appt = get_appointment_by_id(db, acting_user, appt_id)
    
    # Block patients rescheduling completed/cancelled/in_consultation slots
    if acting_user.role == UserRole.PATIENT and appt.status != AppointmentStatus.SCHEDULED:
        raise DoctorOSException(
            code="INVALID_STATE",
            message="Only scheduled appointments can be rescheduled by the patient.",
            status_code=400
        )
        
    clinic = get_or_create_clinic(db)
    clinic_start = clinic.opening_time or time(9, 0)
    clinic_end = clinic.closing_time or time(17, 0)
    
    # Checks
    if acting_user.role == UserRole.PATIENT:
        now = datetime.now()
        booking_dt = datetime.combine(schema.appointment_date, schema.appointment_time)
        if booking_dt < now:
            raise DoctorOSException(
                code="INVALID_BOOKING_TIME",
                message="Cannot schedule appointments in the past.",
                status_code=400
            )
        if schema.appointment_time < clinic_start or schema.appointment_time > clinic_end:
            raise DoctorOSException(
                code="OUT_OF_OPERATING_HOURS",
                message="Requested time is outside clinic hours.",
                status_code=400
            )
            
    # Overlap checking (excluding current appointment id)
    new_start = datetime.combine(schema.appointment_date, schema.appointment_time)
    duration = schema.duration_minutes or appt.duration_minutes
    new_end = new_start + timedelta(minutes=duration)
    
    overlapping = db.query(Appointment).filter(
        Appointment.appointment_date == schema.appointment_date,
        Appointment.status != AppointmentStatus.CANCELLED,
        Appointment.id != appt.id
    ).all()
    
    for o in overlapping:
        o_start = datetime.combine(o.appointment_date, o.appointment_time)
        o_end = o_start + timedelta(minutes=o.duration_minutes)
        if o_start < new_end and o_end > new_start:
            raise DoctorOSException(
                code="APPOINTMENT_OVERLAP",
                message="The requested slot overlaps with an existing appointment.",
                status_code=400
            )
            
    # Update fields
    old_date = appt.appointment_date
    old_time = appt.appointment_time
    
    appt.appointment_date = schema.appointment_date
    appt.appointment_time = schema.appointment_time
    if schema.duration_minutes:
        appt.duration_minutes = schema.duration_minutes
        
    db.commit()
    db.refresh(appt)
    
    audit_service.log_action(
        db=db,
        user_id=acting_user.id,
        action="appointment.reschedule",
        entity_type="appointment",
        entity_id=appt.id,
        details={
            "old_date": str(old_date), "new_date": str(appt.appointment_date),
            "old_time": str(old_time), "new_time": str(appt.appointment_time)
        }
    )
    
    return appt

def cancel_appointment(db: Session, acting_user: User, appt_id: int, reason: str) -> Appointment:
    appt = get_appointment_by_id(db, acting_user, appt_id)
    
    if appt.status in (AppointmentStatus.CANCELLED, AppointmentStatus.COMPLETED):
        raise DoctorOSException(
            code="INVALID_STATE",
            message=f"Cannot cancel appointment with status {appt.status.value}",
            status_code=400
        )
        
    # Cancel associated token if exists
    if appt.queue_token:
        # Mark token skipped
        appt.queue_token.status = QueueTokenStatus.SKIPPED
        
    appt.status = AppointmentStatus.CANCELLED
    db.commit()
    db.refresh(appt)
    
    audit_service.log_action(
        db=db,
        user_id=acting_user.id,
        action="appointment.cancel",
        entity_type="appointment",
        entity_id=appt_id,
        details={"reason": reason}
    )
    
    return appt

# ----------------- Queue Management -----------------

def check_in_patient(db: Session, staff_id: int, appt_id: int) -> QueueToken:
    # 1. Fetch appointment (using UserRole.ADMIN bypass check scope)
    dummy_staff = User(id=staff_id, role=UserRole.RECEPTIONIST)
    appt = get_appointment_by_id(db, dummy_staff, appt_id)
    
    if appt.status != AppointmentStatus.SCHEDULED:
        raise DoctorOSException(
            code="INVALID_STATE",
            message=f"Cannot check in appointment that is already {appt.status.value}.",
            status_code=400
        )
        
    # 2. Check if token already exists
    if appt.queue_token:
        return appt.queue_token
        
    # 3. Daily token number reset calculation (R-QUEUE-01)
    today = date.today()
    max_token = db.query(QueueToken.token_number).filter(
        QueueToken.queue_date == today
    ).order_by(QueueToken.token_number.desc()).first()
    
    new_token_number = (max_token[0] + 1) if max_token else 1
    
    # 4. Create QueueToken
    token = QueueToken(
        appointment_id=appt_id,
        token_number=new_token_number,
        queue_date=today,
        status=QueueTokenStatus.WAITING,
        checked_in_at=datetime.utcnow()
    )
    
    appt.status = AppointmentStatus.CHECKED_IN
    db.add(token)
    db.commit()
    db.refresh(token)
    
    audit_service.log_action(
        db=db,
        user_id=staff_id,
        action="queue.check_in",
        entity_type="queue_token",
        entity_id=token.id,
        details={"token_number": token.token_number, "appointment_id": appt_id}
    )
    
    return token

def get_today_queue(db: Session) -> list[QueueToken]:
    today = date.today()
    return db.query(QueueToken).filter(
        QueueToken.queue_date == today
    ).order_by(QueueToken.token_number.asc()).all()

def update_queue_status(db: Session, staff_id: int, token_id: int, status: QueueTokenStatus) -> QueueToken:
    token = db.query(QueueToken).filter(QueueToken.id == token_id).first()
    if not token:
        raise DoctorOSException(
            code="TOKEN_NOT_FOUND",
            message=f"Queue token with ID {token_id} not found.",
            status_code=404
        )
        
    old_status = token.status
    token.status = status
    
    # Synchronize appointment statuses
    appt = token.appointment
    if status == QueueTokenStatus.WAITING or status == QueueTokenStatus.CALLED:
        appt.status = AppointmentStatus.CHECKED_IN
    elif status == QueueTokenStatus.IN_CONSULTATION:
        appt.status = AppointmentStatus.IN_CONSULTATION
    elif status == QueueTokenStatus.DONE:
        appt.status = AppointmentStatus.COMPLETED
    elif status == QueueTokenStatus.SKIPPED:
        appt.status = AppointmentStatus.NO_SHOW
        
    db.commit()
    db.refresh(token)
    
    audit_service.log_action(
        db=db,
        user_id=staff_id,
        action="queue.status_change",
        entity_type="queue_token",
        entity_id=token_id,
        details={"old_status": old_status.value, "new_status": status.value, "appointment_id": appt.id}
    )
    
    return token
