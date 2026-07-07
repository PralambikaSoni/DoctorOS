import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, Date, ForeignKey, Enum
from sqlalchemy.orm import relationship as sa_relationship
from app.core.database import Base

class ConsultationStatus(str, enum.Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"

class Consultation(Base):
    __tablename__ = "consultations"

    id = Column(Integer, primary_key=True, index=True)
    appointment_id = Column(Integer, ForeignKey("appointments.id", ondelete="CASCADE"), unique=True, nullable=False)
    doctor_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    started_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    chief_complaint = Column(Text, nullable=True)
    vitals_bp = Column(String(20), nullable=True)
    vitals_pulse = Column(String(10), nullable=True)
    vitals_temperature = Column(String(10), nullable=True)
    vitals_weight = Column(String(10), nullable=True)
    vitals_height = Column(String(10), nullable=True)
    clinical_notes = Column(Text, nullable=True)
    status = Column(Enum(ConsultationStatus), default=ConsultationStatus.IN_PROGRESS, nullable=False, index=True)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    appointment = sa_relationship("Appointment")
    doctor = sa_relationship("User")
    diagnoses = sa_relationship("Diagnosis", back_populates="consultation", cascade="all, delete-orphan")
    lab_recommendations = sa_relationship("LabTestRecommendation", back_populates="consultation", cascade="all, delete-orphan")
    radiology_recommendations = sa_relationship("RadiologyRecommendation", back_populates="consultation", cascade="all, delete-orphan")


class Diagnosis(Base):
    __tablename__ = "diagnoses"

    id = Column(Integer, primary_key=True, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id", ondelete="CASCADE"), nullable=False)
    diagnosis_text = Column(String(255), nullable=False)
    icd_code = Column(String(20), nullable=True)
    is_primary = Column(Boolean, default=False, nullable=False)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    consultation = sa_relationship("Consultation", back_populates="diagnoses")


class RecommendationStatus(str, enum.Enum):
    RECOMMENDED = "recommended"
    COMPLETED = "completed"

class LabTestRecommendation(Base):
    __tablename__ = "lab_test_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id", ondelete="CASCADE"), nullable=False)
    test_name = Column(String(150), nullable=False)
    notes = Column(String(255), nullable=True)
    status = Column(Enum(RecommendationStatus), default=RecommendationStatus.RECOMMENDED, nullable=False, index=True)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    consultation = sa_relationship("Consultation", back_populates="lab_recommendations")


class RadiologyRecommendation(Base):
    __tablename__ = "radiology_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id", ondelete="CASCADE"), nullable=False)
    study_name = Column(String(150), nullable=False)
    notes = Column(String(255), nullable=True)
    status = Column(Enum(RecommendationStatus), default=RecommendationStatus.RECOMMENDED, nullable=False, index=True)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    consultation = sa_relationship("Consultation", back_populates="radiology_recommendations")


class MedicalHistoryCategory(str, enum.Enum):
    CHRONIC_CONDITION = "chronic_condition"
    ALLERGY = "allergy"
    SURGERY = "surgery"
    FAMILY_HISTORY = "family_history"
    OTHER = "other"

class MedicalHistory(Base):
    __tablename__ = "medical_history"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    condition = Column(String(255), nullable=False)
    category = Column(Enum(MedicalHistoryCategory), nullable=False)
    notes = Column(Text, nullable=True)
    recorded_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    recorded_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    # Relationships
    patient = sa_relationship("Patient")
    recorder = sa_relationship("User")


class VisitTimelineEventType(str, enum.Enum):
    APPOINTMENT = "appointment"
    CONSULTATION = "consultation"
    PRESCRIPTION = "prescription"
    INVOICE = "invoice"
    DOCUMENT = "document"

class VisitTimelineEvent(Base):
    __tablename__ = "visit_timeline_events"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    event_type = Column(Enum(VisitTimelineEventType), nullable=False)
    reference_id = Column(Integer, nullable=False)  # Polymorphic reference ID
    event_date = Column(DateTime, nullable=False, default=datetime.utcnow)
    summary = Column(String(255), nullable=False)

    # Relationships
    patient = sa_relationship("Patient")
