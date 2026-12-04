from fastapi import APIRouter

from app.api.deps import AdminTenant, SessionDep
from app.schemas.analytics import AnalyticsSummary
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary", response_model=AnalyticsSummary)
async def summary(ctx: AdminTenant, session: SessionDep) -> AnalyticsSummary:
    return await analytics_service.build_summary(session, ctx.tenant_id)
