from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import SessionDep, SettingsDep
from app.models import Tenant
from app.schemas.access import AccessOut, OpenTenantOut

router = APIRouter(tags=["access"])


@router.get("/access", response_model=AccessOut)
async def read_access(settings: SettingsDep) -> AccessOut:
    return AccessOut(open_access=settings.open_access)


@router.get("/open/tenants", response_model=list[OpenTenantOut])
async def list_open_tenants(session: SessionDep, settings: SettingsDep) -> list[OpenTenantOut]:
    if not settings.open_access:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    tenants = await session.scalars(select(Tenant).order_by(Tenant.name, Tenant.created_at))
    return [OpenTenantOut.model_validate(tenant) for tenant in tenants]
