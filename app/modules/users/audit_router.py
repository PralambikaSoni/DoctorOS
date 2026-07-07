from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import get_db
from app.models.audit_log import AuditLog
from app.modules.auth.models import User
from app.modules.users.audit_schemas import AuditLogListResponse

router = APIRouter(tags=["System Audit Logs"])

@router.get("/audit-logs", response_model=AuditLogListResponse)
def get_audit_logs(
    user_id: int | None = Query(None, description="Filter logs by User ID"),
    entity_type: str | None = Query(None, description="Filter logs by Entity Type (e.g. 'patient')"),
    date_from: datetime | None = Query(None, description="Start range for logs lookup"),
    date_to: datetime | None = Query(None, description="End range for logs lookup"),
    page: int = Query(1, ge=1, description="Page index"),
    page_size: int = Query(20, ge=1, le=100, description="Page limit"),
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("admin"))
):
    """
    Retrieves system audit logs. Restricted strictly to Admin role (R-SEC-01).
    """
    query = db.query(AuditLog)
    
    if user_id is not None:
        query = query.filter(AuditLog.user_id == user_id)
    if entity_type is not None:
        query = query.filter(AuditLog.entity_type == entity_type)
    if date_from is not None:
        query = query.filter(AuditLog.performed_at >= date_from)
    if date_to is not None:
        query = query.filter(AuditLog.performed_at <= date_to)
        
    total = query.count()
    offset = (page - 1) * page_size
    items = query.order_by(AuditLog.performed_at.desc()).offset(offset).limit(page_size).all()
    
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size
    }
