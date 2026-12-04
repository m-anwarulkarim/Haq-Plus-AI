import uuid

from pydantic import BaseModel, ConfigDict


class AccessOut(BaseModel):
    open_access: bool


class OpenTenantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    is_active: bool
