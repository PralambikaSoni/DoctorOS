from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.core.exceptions import DoctorOSException
from app.modules.auth.models import User, UserRole
from app.modules.patients.models import Patient, FamilyMember, Document, DocumentCategory
from app.modules.patients.schemas import PatientCreate, PatientUpdate, FamilyMemberCreate, FamilyMemberUpdate
from app.services import file_service, audit_service

def list_patients(db: Session, query: str | None = None, phone: str | None = None, page: int = 1, page_size: int = 20):
    db_query = db.query(Patient).filter(Patient.is_active == True)
    
    if query:
        db_query = db_query.filter(Patient.full_name.ilike(f"%{query}%"))
    if phone:
        db_query = db_query.filter(Patient.phone.like(f"%{phone}%"))
        
    total = db_query.count()
    offset = (page - 1) * page_size
    items = db_query.offset(offset).limit(page_size).all()
    
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size
    }

def get_patient_by_id(db: Session, patient_id: int) -> Patient:
    patient = db.query(Patient).filter(Patient.id == patient_id, Patient.is_active == True).first()
    if not patient:
        raise DoctorOSException(
            code="PATIENT_NOT_FOUND",
            message=f"Patient with id {patient_id} does not exist",
            status_code=404
        )
    return patient

def get_patient_by_user_id(db: Session, user_id: int) -> Patient:
    patient = db.query(Patient).filter(Patient.user_id == user_id, Patient.is_active == True).first()
    if not patient:
        raise DoctorOSException(
            code="PATIENT_NOT_FOUND",
            message="No patient profile is linked to this user account.",
            status_code=404
        )
    return patient

def create_patient(db: Session, staff_id: int, schema: PatientCreate, force: bool = False) -> Patient:
    # 1. Check if patient phone already exists (R-PAT-01)
    existing_patient = db.query(Patient).filter(Patient.phone == schema.phone, Patient.is_active == True).first()
    
    if existing_patient:
        if not force:
            raise DoctorOSException(
                code="PATIENT_PHONE_EXISTS",
                message=f"A patient with this phone number already exists (id {existing_patient.id}). Did you mean to open their record instead?",
                status_code=409
            )
        action = "patient.create_despite_duplicate_warning"
    else:
        action = "patient.create"

    new_patient = Patient(
        full_name=schema.full_name,
        date_of_birth=schema.date_of_birth,
        gender=schema.gender,
        phone=schema.phone,
        email=schema.email,
        address=schema.address,
        blood_group=schema.blood_group,
        height_cm=schema.height_cm,
        weight_kg=schema.weight_kg,
        emergency_contact_name=schema.emergency_contact_name,
        emergency_contact_phone=schema.emergency_contact_phone,
        known_allergies=schema.known_allergies,
        is_active=True
    )
    db.add(new_patient)
    db.commit()
    db.refresh(new_patient)
    
    # Audit log
    audit_service.log_action(
        db=db,
        user_id=staff_id,
        action=action,
        entity_type="patient",
        entity_id=new_patient.id,
        details={"phone": new_patient.phone, "name": new_patient.full_name}
    )
    
    return new_patient

def update_patient(db: Session, acting_user: User, patient_id: int, schema: PatientUpdate) -> Patient:
    patient = get_patient_by_id(db, patient_id)
    
    # R-SEC-01 Patient Data Isolation:
    if acting_user.role == UserRole.PATIENT:
        if patient.user_id != acting_user.id:
            raise DoctorOSException(
                code="FORBIDDEN",
                message="You do not have permission to modify this patient profile",
                status_code=403
            )
        # Enforce that patient role cannot update Name or Date of Birth
        updates_requested = schema.model_dump(exclude_unset=True)
        if "full_name" in updates_requested or "date_of_birth" in updates_requested:
            raise DoctorOSException(
                code="READ_ONLY_FIELD",
                message="Patients cannot update their name or date of birth. Contact the clinic to make corrections.",
                status_code=400
            )

    updates = {}
    for field, value in schema.model_dump(exclude_unset=True).items():
        setattr(patient, field, value)
        updates[field] = str(value) if value is not None else None
        
    db.commit()
    db.refresh(patient)
    
    if updates:
        audit_service.log_action(
            db=db,
            user_id=acting_user.id,
            action="patient.update",
            entity_type="patient",
            entity_id=patient.id,
            details=updates
        )
        
    return patient

def soft_delete_patient(db: Session, doctor_id: int, patient_id: int) -> None:
    # R-PAT-03 No hard delete, deactivation only
    patient = get_patient_by_id(db, patient_id)
    patient.is_active = False
    db.commit()
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="patient.deactivate",
        entity_type="patient",
        entity_id=patient_id,
        details={"status": "deactivated"}
    )

# ----------------- Family Members CRUD -----------------

def list_family_members(db: Session, acting_user: User, patient_id: int) -> list[FamilyMember]:
    # Check R-SEC-01 Patient Data Isolation
    if acting_user.role == UserRole.PATIENT:
        patient = get_patient_by_id(db, patient_id)
        if patient.user_id != acting_user.id:
            raise DoctorOSException(
                code="FORBIDDEN",
                message="Access denied: patient data isolation check failed.",
                status_code=403
            )
            
    return db.query(FamilyMember).filter(FamilyMember.primary_patient_id == patient_id).all()

def get_family_member_by_id(db: Session, acting_user: User, patient_id: int, fm_id: int) -> FamilyMember:
    # Check isolation
    if acting_user.role == UserRole.PATIENT:
        patient = get_patient_by_id(db, patient_id)
        if patient.user_id != acting_user.id:
            raise DoctorOSException(
                code="FORBIDDEN",
                message="Access denied: patient data isolation check failed.",
                status_code=403
            )
            
    fm = db.query(FamilyMember).filter(FamilyMember.id == fm_id, FamilyMember.primary_patient_id == patient_id).first()
    if not fm:
        raise DoctorOSException(
            code="FAMILY_MEMBER_NOT_FOUND",
            message=f"Family member with ID {fm_id} not found under patient {patient_id}",
            status_code=404
        )
    return fm

def create_family_member(db: Session, acting_user: User, patient_id: int, schema: FamilyMemberCreate) -> FamilyMember:
    # Check isolation
    if acting_user.role == UserRole.PATIENT:
        patient = get_patient_by_id(db, patient_id)
        if patient.user_id != acting_user.id:
            raise DoctorOSException(
                code="FORBIDDEN",
                message="You do not have permission to add family members to this profile.",
                status_code=403
            )
            
    fm = FamilyMember(
        primary_patient_id=patient_id,
        full_name=schema.full_name,
        date_of_birth=schema.date_of_birth,
        gender=schema.gender,
        relationship=schema.relationship,
        known_allergies=schema.known_allergies
    )
    db.add(fm)
    db.commit()
    db.refresh(fm)
    
    audit_service.log_action(
        db=db,
        user_id=acting_user.id,
        action="family_member.create",
        entity_type="family_member",
        entity_id=fm.id,
        details={"name": fm.full_name, "relationship": fm.relationship, "patient_id": patient_id}
    )
    
    return fm

def update_family_member(db: Session, acting_user: User, patient_id: int, fm_id: int, schema: FamilyMemberUpdate) -> FamilyMember:
    fm = get_family_member_by_id(db, acting_user, patient_id, fm_id)
    
    updates = {}
    for field, value in schema.model_dump(exclude_unset=True).items():
        setattr(fm, field, value)
        updates[field] = str(value) if value is not None else None
        
    db.commit()
    db.refresh(fm)
    
    if updates:
        audit_service.log_action(
            db=db,
            user_id=acting_user.id,
            action="family_member.update",
            entity_type="family_member",
            entity_id=fm.id,
            details=updates
        )
        
    return fm

def delete_family_member(db: Session, acting_user: User, patient_id: int, fm_id: int) -> None:
    fm = get_family_member_by_id(db, acting_user, patient_id, fm_id)
    
    db.delete(fm)
    db.commit()
    
    audit_service.log_action(
        db=db,
        user_id=acting_user.id,
        action="family_member.delete",
        entity_type="family_member",
        entity_id=fm_id,
        details={"patient_id": patient_id}
    )

# ----------------- Document Upload CRUD -----------------

def list_patient_documents(db: Session, acting_user: User, patient_id: int) -> list[Document]:
    # Check isolation
    if acting_user.role == UserRole.PATIENT:
        patient = get_patient_by_id(db, patient_id)
        if patient.user_id != acting_user.id:
            raise DoctorOSException(
                code="FORBIDDEN",
                message="Access denied: patient data isolation check failed.",
                status_code=403
            )
            
    return db.query(Document).filter(Document.patient_id == patient_id).all()

def get_document_by_id(db: Session, acting_user: User, doc_id: int) -> Document:
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise DoctorOSException(
            code="DOCUMENT_NOT_FOUND",
            message=f"Document with ID {doc_id} not found.",
            status_code=404
        )
        
    # Check R-SEC-01 Patient Data Isolation:
    if acting_user.role == UserRole.PATIENT:
        patient = get_patient_by_id(db, doc.patient_id)
        if patient.user_id != acting_user.id:
            raise DoctorOSException(
                code="FORBIDDEN",
                message="Access denied: patient data isolation check failed.",
                status_code=403
            )
            
    return doc

def upload_patient_document(db: Session, acting_user: User, patient_id: int, file, category: DocumentCategory) -> Document:
    # Check isolation
    if acting_user.role == UserRole.PATIENT:
        patient = get_patient_by_id(db, patient_id)
        if patient.user_id != acting_user.id:
            raise DoctorOSException(
                code="FORBIDDEN",
                message="You do not have permission to upload files to this patient profile.",
                status_code=403
            )
            
    # Save the physical file on disk
    saved_path = file_service.save_upload(file, subfolder=f"patient_{patient_id}")
    
    doc = Document(
        patient_id=patient_id,
        uploaded_by_user_id=acting_user.id,
        file_name=file.filename,
        file_path=saved_path,
        file_type=file.content_type,
        category=category
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    
    audit_service.log_action(
        db=db,
        user_id=acting_user.id,
        action="document.upload",
        entity_type="document",
        entity_id=doc.id,
        details={"file_name": doc.file_name, "category": doc.category.value, "patient_id": patient_id}
    )
    
    return doc

def delete_patient_document(db: Session, acting_user: User, patient_id: int, doc_id: int) -> None:
    doc = get_document_by_id(db, acting_user, doc_id)
    if doc.patient_id != patient_id:
        raise DoctorOSException(
            code="DOCUMENT_MISMATCH",
            message=f"Document with ID {doc_id} does not belong to patient {patient_id}.",
            status_code=400
        )
        
    # Delete metadata from database
    db.delete(doc)
    db.commit()
    
    # Delete physical file from disk
    file_service.delete_upload(doc.file_path)
    
    audit_service.log_action(
        db=db,
        user_id=acting_user.id,
        action="document.delete",
        entity_type="document",
        entity_id=doc_id,
        details={"file_name": doc.file_name, "patient_id": patient_id}
    )
