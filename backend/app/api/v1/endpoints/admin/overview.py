from fastapi import APIRouter

from app.api.deps import SessionDep
from app.schemas.admin.overview import Overview
from app.services.admin import overview as overview_service

router = APIRouter(tags=["admin"])


@router.get("/overview", response_model=Overview)
async def read_overview(session: SessionDep) -> Overview:
    return await overview_service.build_overview(session)
