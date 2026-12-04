import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    actor: str
    action: str
    entity_type: str
    entity_id: str | None
    tenant_id: uuid.UUID | None
    tenant_name: str | None = None
    summary: str
    details: dict[str, Any] | None
