from fastapi import APIRouter, Depends

from app.api.admin_deps import require_admin
from app.api.v1.endpoints.admin import (
    audit,
    conversations,
    integration,
    integration_webhook,
    keys,
    orders,
    overview,
    products,
    system,
    tenants,
)

router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])
for module in (
    overview,
    tenants,
    keys,
    integration,
    integration_webhook,
    products,
    orders,
    conversations,
    audit,
    system,
):
    router.include_router(module.router)
