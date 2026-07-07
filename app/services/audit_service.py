import json
from sqlalchemy.orm import Session
from app.models.audit_log import AuditLog

def log_action(
    db: Session,
    user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int,
    details: dict | None = None,
    ip_address: str | None = None
) -> AuditLog:
    """
    Log a mutating action to the append-only audit_log table.
    All parameters are parameterized via SQLAlchemy to avoid SQL injection.
    """
    details_str = json.dumps(details) if details is not None else None
    
    db_log = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details_json=details_str,
        ip_address=ip_address
    )
    db.add(db_log)
    db.commit()
    db.refresh(db_log)
    return db_log
