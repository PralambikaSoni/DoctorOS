from datetime import datetime
from pydantic import BaseModel

class AuditLogResponse(BaseModel):
    id: int
    user_id: int | None = None
    action: str
    entity_type: str
    entity_id: int
    details_json: str | None = None
    ip_address: str | None = None
    performed_at: datetime

    model_config = {
        "from_attributes": True
    }

class AuditLogListResponse(BaseModel):
    items: list[AuditLogResponse]
    total: int
    page: int
    page_size: int
