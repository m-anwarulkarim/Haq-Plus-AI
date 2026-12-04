import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import SessionDep
from app.api.v1.endpoints.admin.params import PageDep
from app.schemas.admin.audit import AuditLogOut
from app.schemas.admin.common import Page
from app.services.admin import audit

router = APIRouter(tags=["admin"])


@router.get("/audit", response_model=Page[AuditLogOut])
async def list_audit(
    session: SessionDep,
    params: PageDep,
    tenant_id: uuid.UUID | None = None,
    entity_type: Annotated[str | None, Query(max_length=50)] = None,
    action: Annotated[str | None, Query(max_length=100)] = None,
) -> Page[AuditLogOut]:
    rows, total = await audit.list_logs(
        session, params, tenant_id=tenant_id, entity_type=entity_type, action=action
    )
    return Page(
        items=[audit.to_out(entry, name) for entry, name in rows],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )
