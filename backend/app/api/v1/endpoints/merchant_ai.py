"""Multi-tenant Merchant Admin AI endpoints (/api/v1/merchant-ai/*) for any e-commerce platform."""

import json
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from app.agents.llm_resilience import LlmBusyError, LlmUnavailableError
from app.agents.runtime import ChatRuntime, LlmNotConfiguredError, get_chat_runtime
from app.api.deps import AdminTenant, SessionDep, require_active_ai_subscription
from app.services import merchant_ai_service
from app.services.bg_remover import BackgroundMode
from app.services.llm_settings_service import load_llm_config

router = APIRouter(prefix="/merchant-ai", tags=["merchant-ai"])

MAX_PHOTO_BYTES = 8 * 1024 * 1024  # 8 MB


def _require_merchant_ai(ctx: AdminTenant, feature_key: str | None = None) -> None:
    require_active_ai_subscription(ctx)
    if not ctx.merchant_ai_enabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "MERCHANT_AI_DISABLED")
    if feature_key and not ctx.merchant_ai_features.get(feature_key, True):
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"AI_FEATURE_LOCKED:{feature_key}")


async def _get_llm_or_503(session: SessionDep, runtime: ChatRuntime) -> Any:
    try:
        cfg = await load_llm_config(session)
        return runtime.get_llm(
            llm_model=cfg.llm_model,
            llm_fallback_models=cfg.llm_fallback_models,
            ollama_base_url=cfg.ollama_base_url,
        )
    except LlmNotConfiguredError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "AI model is not configured on this server.",
        ) from exc


class ParseOrderRequest(BaseModel):
    text: str = Field(..., min_length=4, max_length=3500)
    catalog: list[dict[str, Any]] = Field(default_factory=list)


class GenericJsonPayload(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict)


@router.get("/status")
async def merchant_ai_status(ctx: AdminTenant) -> dict[str, Any]:
    return {
        "enabled": ctx.merchant_ai_enabled and not ctx.is_subscription_expired,
        "tenant_name": ctx.tenant_name,
        "plan_name": ctx.plan_name,
        "is_subscription_expired": ctx.is_subscription_expired,
        "subscription_expires_at": ctx.subscription_expires_at,
        "features": ctx.merchant_ai_features,
    }


@router.post("/product-from-photo")
async def product_from_photo(
    ctx: AdminTenant,
    session: SessionDep,
    runtime: Annotated[ChatRuntime, Depends(get_chat_runtime)],
    image: UploadFile | None = File(default=None),
    image_url: str | None = Form(default=None),
    background_mode: BackgroundMode = Form(default="studio_white"),
    categories_json: str = Form(default="[]"),
    hint: str | None = Form(default=None),
    store_name: str | None = Form(default=None),
) -> dict[str, Any]:
    """Generate cleaned WebP product image + bilingual title, description, specs, and SEO from 1 photo."""
    _require_merchant_ai(ctx, "photo_listing")
    llm = await _get_llm_or_503(session, runtime)

    raw_bytes: bytes | None = None
    if image is not None:
        raw_bytes = await image.read(MAX_PHOTO_BYTES + 1)
        if len(raw_bytes) > MAX_PHOTO_BYTES:
            raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Image exceeds 8 MB limit")
    elif image_url and image_url.startswith(("http://", "https://")):
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
            resp = await client.get(image_url)
            resp.raise_for_status()
            if len(resp.content) > MAX_PHOTO_BYTES:
                raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Image exceeds 8 MB limit")
            raw_bytes = resp.content

    if not raw_bytes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Provide an image file or image_url")

    try:
        categories = json.loads(categories_json) if categories_json else []
        if not isinstance(categories, list):
            categories = []
    except Exception:
        categories = []

    try:
        return await merchant_ai_service.generate_product_from_photo(
            llm,
            raw_bytes,
            background_mode=background_mode,
            categories=[str(c) for c in categories],
            hint=hint,
            store_name=store_name or ctx.tenant_name,
        )
    except (LlmBusyError, LlmUnavailableError) as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"AI generation failed: {exc}") from exc


@router.post("/parse-order")
async def parse_order(
    body: ParseOrderRequest,
    ctx: AdminTenant,
    session: SessionDep,
    runtime: Annotated[ChatRuntime, Depends(get_chat_runtime)],
) -> merchant_ai_service.ParsedOrderOut:
    _require_merchant_ai(ctx, "order_parser")
    llm = await _get_llm_or_503(session, runtime)
    return await merchant_ai_service.parse_order_message(llm, body.text, body.catalog)


@router.post("/landing-copy")
async def landing_copy(
    body: GenericJsonPayload,
    ctx: AdminTenant,
    session: SessionDep,
    runtime: Annotated[ChatRuntime, Depends(get_chat_runtime)],
) -> merchant_ai_service.LandingCopyOut:
    _require_merchant_ai(ctx, "landing_copy")
    llm = await _get_llm_or_503(session, runtime)
    return await merchant_ai_service.generate_landing_copy(llm, body.data)


@router.post("/order-risk")
async def order_risk(
    body: GenericJsonPayload,
    ctx: AdminTenant,
    session: SessionDep,
    runtime: Annotated[ChatRuntime, Depends(get_chat_runtime)],
) -> merchant_ai_service.OrderRiskOut:
    _require_merchant_ai(ctx, "order_risk")
    llm = await _get_llm_or_503(session, runtime)
    return await merchant_ai_service.analyze_order_risk(llm, body.data)


@router.post("/recovery-pitch")
async def recovery_pitch(
    body: GenericJsonPayload,
    ctx: AdminTenant,
    session: SessionDep,
    runtime: Annotated[ChatRuntime, Depends(get_chat_runtime)],
) -> merchant_ai_service.RecoveryPitchOut:
    _require_merchant_ai(ctx, "recovery_pitch")
    llm = await _get_llm_or_503(session, runtime)
    payload = {"store_name": ctx.tenant_name, **body.data}
    return await merchant_ai_service.generate_recovery_pitch(llm, payload)


@router.post("/business-brief")
async def business_brief(
    body: GenericJsonPayload,
    ctx: AdminTenant,
    session: SessionDep,
    runtime: Annotated[ChatRuntime, Depends(get_chat_runtime)],
) -> merchant_ai_service.BusinessBriefOut:
    _require_merchant_ai(ctx, "business_brief")
    llm = await _get_llm_or_503(session, runtime)
    return await merchant_ai_service.generate_business_brief(llm, body.data)


@router.post("/review-reply")
async def review_reply(
    body: GenericJsonPayload,
    ctx: AdminTenant,
    session: SessionDep,
    runtime: Annotated[ChatRuntime, Depends(get_chat_runtime)],
) -> merchant_ai_service.ReviewReplyOut:
    _require_merchant_ai(ctx, "review_reply")
    llm = await _get_llm_or_503(session, runtime)
    payload = {"store_name": ctx.tenant_name, **body.data}
    return await merchant_ai_service.generate_review_reply(llm, payload)


@router.post("/copilot")
async def admin_copilot(
    body: GenericJsonPayload,
    ctx: AdminTenant,
    session: SessionDep,
    runtime: Annotated[ChatRuntime, Depends(get_chat_runtime)],
) -> merchant_ai_service.CopilotReplyOut:
    _require_merchant_ai(ctx, "admin_copilot")
    llm = await _get_llm_or_503(session, runtime)
    return await merchant_ai_service.ask_admin_copilot(llm, body.data)
