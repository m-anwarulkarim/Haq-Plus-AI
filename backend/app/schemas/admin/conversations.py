import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.admin.common import TenantRef


class ConversationListItem(BaseModel):
    id: uuid.UUID
    tenant: TenantRef
    customer_ref: str
    message_count: int
    created_at: datetime
    last_message_at: datetime
    order_id: uuid.UUID | None
    order_reference: str | None


class TranscriptMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    at: datetime | None = None


class ConversationDetail(ConversationListItem):
    messages: list[TranscriptMessage]
