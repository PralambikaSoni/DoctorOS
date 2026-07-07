import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship as sa_relationship
from app.core.database import Base

class MedicineForm(str, enum.Enum):
    TABLET = "tablet"
    CAPSULE = "capsule"
    SYRUP = "syrup"
    INJECTION = "injection"
    OINTMENT = "ointment"
    DROPS = "drops"
    OTHER = "other"

class Medicine(Base):
    __tablename__ = "medicines"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), unique=True, index=True, nullable=False)
    generic_name = Column(String(150), nullable=True)
    form = Column(Enum(MedicineForm), default=MedicineForm.TABLET, nullable=False)
    strength = Column(String(50), nullable=True)  # e.g., "500mg"
    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class Prescription(Base):
    __tablename__ = "prescriptions"

    id = Column(Integer, primary_key=True, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id", ondelete="CASCADE"), unique=True, nullable=False)
    issued_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    advice = Column(Text, nullable=True)  # general advice/instructions
    is_locked = Column(Boolean, default=False, nullable=False)
    pdf_path = Column(String(255), nullable=True)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    consultation = sa_relationship("Consultation")
    items = sa_relationship("PrescriptionItem", back_populates="prescription", cascade="all, delete-orphan")


class PrescriptionItem(Base):
    __tablename__ = "prescription_items"

    id = Column(Integer, primary_key=True, index=True)
    prescription_id = Column(Integer, ForeignKey("prescriptions.id", ondelete="CASCADE"), nullable=False)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False)
    dosage = Column(String(50), nullable=False)  # e.g., "1-0-1"
    frequency = Column(String(50), nullable=True)  # e.g., "After food"
    duration_days = Column(Integer, nullable=True)
    special_instructions = Column(String(255), nullable=True)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    prescription = sa_relationship("Prescription", back_populates="items")
    medicine = sa_relationship("Medicine")
