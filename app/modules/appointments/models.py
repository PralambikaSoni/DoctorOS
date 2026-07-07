import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Date, Time, DateTime, Boolean, ForeignKey, Enum
from sqlalchemy.orm import relationship as sa_relationship
from app.core.database import Base

class AppointmentStatus(str, enum.Enum):
    SCHEDULED = "scheduled"
    CHECKED_IN = "checked_in"
    IN_CONSULTATION = "in_consultation"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"

class AppointmentSource(str, enum.Enum):
    PATIENT_PORTAL = "patient_portal"
    RECEPTIONIST = "receptionist"
    WALK_IN = "walk_in"

class AppointmentSubjectType(str, enum.Enum):
    SELF = "self"
    FAMILY_MEMBER = "family_member"

class Appointment(Base):
    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    subject_type = Column(Enum(AppointmentSubjectType), default=AppointmentSubjectType.SELF, nullable=False)
    family_member_id = Column(Integer, ForeignKey("family_members.id", ondelete="SET NULL"), nullable=True)
    appointment_date = Column(Date, nullable=False, index=True)
    appointment_time = Column(Time, nullable=False)
    duration_minutes = Column(Integer, default=15, nullable=False)
    status = Column(Enum(AppointmentStatus), default=AppointmentStatus.SCHEDULED, nullable=False, index=True)
    source = Column(Enum(AppointmentSource), nullable=False)
    reason_for_visit = Column(String(255), nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    patient = sa_relationship("Patient")
    family_member = sa_relationship("FamilyMember")
    creator = sa_relationship("User")
    queue_token = sa_relationship("QueueToken", back_populates="appointment", uselist=False, cascade="all, delete-orphan")


class QueueTokenStatus(str, enum.Enum):
    WAITING = "waiting"
    CALLED = "called"
    IN_CONSULTATION = "in_consultation"
    DONE = "done"
    SKIPPED = "skipped"

class QueueToken(Base):
    __tablename__ = "queue_tokens"

    id = Column(Integer, primary_key=True, index=True)
    appointment_id = Column(Integer, ForeignKey("appointments.id", ondelete="CASCADE"), unique=True, nullable=False)
    token_number = Column(Integer, nullable=False)
    queue_date = Column(Date, nullable=False, index=True)
    status = Column(Enum(QueueTokenStatus), default=QueueTokenStatus.WAITING, nullable=False, index=True)
    checked_in_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    appointment = sa_relationship("Appointment", back_populates="queue_token")
