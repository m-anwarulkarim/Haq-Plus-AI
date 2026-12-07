from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.deps import AdminTenant, SessionDep
from app.models import ApiKey, Tenant
from app.schemas.tenant import TenantMe

router = APIRouter(tags=["tenant"])


@router.get("/me", response_model=TenantMe)
async def read_me(ctx: AdminTenant, session: SessionDep) -> TenantMe:
    tenant = await session.get(Tenant, ctx.tenant_id)
    if tenant is None:
        raise HTTPException(404, "Tenant not found")
    public_key = await session.scalar(
        select(ApiKey.public_key)
        .where(ApiKey.tenant_id == tenant.id, ApiKey.is_active.is_(True))
        .order_by(ApiKey.created_at.desc())
        .limit(1)
    )
    return TenantMe(
        id=tenant.id,
        name=tenant.name,
        slug=tenant.slug,
        public_key=public_key,
        plan_name=ctx.plan_name,
        monthly_fee_bdt=ctx.monthly_fee_bdt,
        subscription_expires_at=ctx.subscription_expires_at,
        is_subscription_expired=ctx.is_subscription_expired,
        portal_menus=ctx.portal_menus,
        merchant_ai_features=ctx.merchant_ai_features,
    )
