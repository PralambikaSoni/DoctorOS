from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Numeric, Time, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.core.database import Base

class Clinic(Base):
    __tablename__ = "clinic"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    address = Column(Text, nullable=True)
    phone = Column(String(20), nullable=True)
    email = Column(String(255), nullable=True)
    logo_path = Column(String(255), nullable=True)
    opening_time = Column(Time, nullable=True)
    closing_time = Column(Time, nullable=True)
    consultation_fee_default = Column(Numeric(10, 2), nullable=True, default=0.00)
    timezone = Column(String(50), nullable=False, default="Asia/Kolkata")
    
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

class DoctorProfile(Base):
    __tablename__ = "doctor_profile"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    qualification = Column(String(255), nullable=True)
    specialization = Column(String(150), nullable=True)
    registration_number = Column(String(100), nullable=True)
    bio = Column(Text, nullable=True)
    signature_image_path = Column(String(255), nullable=True)
    years_of_experience = Column(Integer, nullable=True)
    
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="doctor_profile")
