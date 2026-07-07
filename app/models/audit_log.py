from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.core.database import Base

class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(100), nullable=False)  # e.g., "patient.create", "prescription.lock"
    entity_type = Column(String(50), nullable=False)  # e.g., "patient", "prescription"
    entity_id = Column(Integer, nullable=False)
    details_json = Column(Text, nullable=True)  # Stored as serialized JSON string
    ip_address = Column(String(45), nullable=True)
    performed_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    # Relationship to user
    user = relationship("User", back_populates="audit_logs")
