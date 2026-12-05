import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.agents.runtime import ChatRuntime, get_chat_runtime
from app.api.deps import SessionDep
from app.api.v1.endpoints.admin.params import PageDep
from app.schemas.admin.common import Page
from app.schemas.admin.customers import EraseCustomerIn, EraseCustomerOut
from app.schemas.admin.tenants import (
    TenantCreate,
    TenantCreated,
    TenantDetail,
    TenantListItem,
    TenantOut,
    TenantUpdate,
)
from app.schemas.widget import WidgetSettingsIn, WidgetSettingsOut
from app.services import widget_settings
from app.services.admin import customers as customer_admin
from app.services.admin import tenants as tenant_admin

router = APIRouter(prefix="/tenants", tags=["admin"])


@router.get("", response_model=Page[TenantListItem])
async def list_tenants(
    session: SessionDep,
    params: PageDep,
    search: Annotated[str | None, Query(max_length=100)] = None,
    status_filter: Annotated[Literal["active", "suspended", "all"], Query(alias="status")] = "all",
    sort: Literal["created_desc", "name_asc", "sales_desc"] = "created_desc",
) -> Page[TenantListItem]:
    items, total = await tenant_admin.list_tenants(
        session, params, search=search, status=status_filter, sort=sort
    )
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)


@router.post("", response_model=TenantCreated, status_code=status.HTTP_201_CREATED)
async def create_tenant(body: TenantCreate, session: SessionDep) -> TenantCreated:
    issued = await tenant_admin.create_tenant(session, body)
    return TenantCreated(
        tenant=TenantOut.model_validate(issued.tenant),
        public_key=issued.public_key,
        secret_key=issued.secret_key,
    )


@router.get("/{tenant_id}", response_model=TenantDetail)
async def read_tenant(tenant_id: uuid.UUID, session: SessionDep) -> TenantDetail:
    return await tenant_admin.tenant_detail(session, tenant_id)


@router.patch("/{tenant_id}", response_model=TenantOut)
async def update_tenant(tenant_id: uuid.UUID, body: TenantUpdate, session: SessionDep) -> TenantOut:
    return TenantOut.model_validate(await tenant_admin.update_tenant(session, tenant_id, body))


@router.delete("/{tenant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tenant(
    tenant_id: uuid.UUID,
    session: SessionDep,
    confirm_slug: Annotated[str, Query(min_length=1, max_length=100)],
    runtime: ChatRuntime = Depends(get_chat_runtime),
) -> Response:
    await tenant_admin.delete_tenant(session, tenant_id, confirm_slug, runtime)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{tenant_id}/erase-customer-data", response_model=EraseCustomerOut)
async def erase_customer_data(
    tenant_id: uuid.UUID,
    body: EraseCustomerIn,
    session: SessionDep,
    runtime: ChatRuntime = Depends(get_chat_runtime),
) -> EraseCustomerOut:
    return await customer_admin.erase_customer(session, tenant_id, body, runtime)


@router.get("/{tenant_id}/widget", response_model=WidgetSettingsOut)
async def read_widget(tenant_id: uuid.UUID, session: SessionDep) -> WidgetSettingsOut:
    return await widget_settings.get_settings(session, tenant_id)


@router.put("/{tenant_id}/widget", response_model=WidgetSettingsOut)
async def replace_widget(
    tenant_id: uuid.UUID, body: WidgetSettingsIn, session: SessionDep
) -> WidgetSettingsOut:
    return await widget_settings.replace_settings(session, tenant_id, body, audited=True)
