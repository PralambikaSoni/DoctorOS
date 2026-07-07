import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, Date, DateTime, Enum, ForeignKey, Text
from sqlalchemy.orm import relationship as sa_relationship
from app.core.database import Base

class PatientGender(str, enum.Enum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"
    UNSPECIFIED = "unspecified"

class Patient(Base):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True)
    full_name = Column(String(150), nullable=False)
    date_of_birth = Column(Date, nullable=True)
    gender = Column(Enum(PatientGender), default=PatientGender.UNSPECIFIED, nullable=False)
    phone = Column(String(20), nullable=False, index=True)  # Primary contact + dedup key
    email = Column(String(255), nullable=True)
    address = Column(Text, nullable=True)
    blood_group = Column(String(5), nullable=True)
    height_cm = Column(String(10), nullable=True)
    weight_kg = Column(String(10), nullable=True)
    emergency_contact_name = Column(String(150), nullable=True)
    emergency_contact_phone = Column(String(20), nullable=True)
    known_allergies = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationship back to the User model (if registered)
    user = sa_relationship("User", foreign_keys=[user_id])
    
    # New relationships for dependents and uploaded documents
    family_members = sa_relationship("FamilyMember", back_populates="primary_patient", cascade="all, delete-orphan")
    documents = sa_relationship("Document", back_populates="patient", cascade="all, delete-orphan")


class FamilyMember(Base):
    __tablename__ = "family_members"

    id = Column(Integer, primary_key=True, index=True)
    primary_patient_id = Column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    full_name = Column(String(150), nullable=False)
    date_of_birth = Column(Date, nullable=True)
    gender = Column(Enum(PatientGender), default=PatientGender.UNSPECIFIED, nullable=False)
    relationship = Column(String(50), nullable=False)  # e.g., "Son", "Spouse", "Mother"
    known_allergies = Column(Text, nullable=True)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    primary_patient = sa_relationship("Patient", back_populates="family_members")


class DocumentCategory(str, enum.Enum):
    LAB_REPORT = "lab_report"
    PRESCRIPTION_EXTERNAL = "prescription_external"
    ID_PROOF = "id_proof"
    OTHER = "other"


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    uploaded_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    file_name = Column(String(255), nullable=False)
    file_path = Column(String(255), nullable=False)
    file_type = Column(String(50), nullable=True)
    category = Column(Enum(DocumentCategory), default=DocumentCategory.OTHER, nullable=False)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    patient = sa_relationship("Patient", back_populates="documents")
    uploader = sa_relationship("User")
