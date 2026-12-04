import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class WebhookAckOut(BaseModel):
    status: Literal["processed", "ignored", "duplicate"]


class WebhookStatusOut(BaseModel):
    enabled: bool
    url: str | None  # path only; the UI prepends its own API origin
    has_secret: bool
    events_last_24h: int
    last_event_at: datetime | None


class WebhookSecretOut(BaseModel):
    secret: str  # shown once; only the encrypted value is stored


class WebhookEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_id: str
    event_type: str
    status: str
    received_at: datetime
    error: str | None
