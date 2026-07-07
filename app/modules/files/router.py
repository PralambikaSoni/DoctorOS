from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import get_db
from app.core.exceptions import DoctorOSException
from app.modules.auth.models import User, UserRole
from app.modules.patients.models import Document, Patient
from app.services import file_service

router = APIRouter(prefix="/files", tags=["Secure Files Delivery"])

@router.get("/{id}")
def stream_secure_file(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """
    Securely streams stored files (lab reports, proofs) after checking
    access permissions. Patients can only stream their own or their linked
    family members' files (R-SEC-01). Staff can access all documents.
    """
    # 1. Fetch document metadata
    doc = db.query(Document).filter(Document.id == id).first()
    if not doc:
        raise DoctorOSException(
            code="FILE_NOT_FOUND",
            message=f"File with ID {id} does not exist.",
            status_code=404
        )
        
    # 2. Check patient isolation permissions (R-SEC-01)
    if current_user.role == UserRole.PATIENT:
        patient = db.query(Patient).filter(Patient.id == doc.patient_id, Patient.is_active == True).first()
        if not patient or patient.user_id != current_user.id:
            raise DoctorOSException(
                code="FORBIDDEN",
                message="Access denied: you do not have permission to view this file.",
                status_code=403
            )
            
    # 3. Resolve absolute file path and verify bounds
    try:
        abs_path = file_service.get_upload_path(doc.file_path)
    except Exception as e:
        raise DoctorOSException(
            code="ACCESS_DENIED",
            message=str(e),
            status_code=403
        )
        
    # 4. Stream the file using FileResponse
    return FileResponse(
        path=abs_path,
        filename=doc.file_name,
        media_type=doc.file_type
    )
