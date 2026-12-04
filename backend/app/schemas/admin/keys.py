import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class KeyCreate(BaseModel):
    label: Label = "default"


class KeyUpdate(BaseModel):
    label: Label | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def _reject_null(self) -> Self:
        for field in ("label", "is_active"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class KeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    public_key: str
    label: str
    is_active: bool
    created_at: datetime
    last_used_at: datetime | None


class KeyIssued(BaseModel):
    key: KeyOut
    secret_key: str = Field(description="Shown once; only a hash is stored.")
