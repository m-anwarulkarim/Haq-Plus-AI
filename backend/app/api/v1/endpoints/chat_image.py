import asyncio
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import ValidationError
from starlette.datastructures import UploadFile

from app.agents.runtime import ChatRuntime, get_chat_runtime
from app.api.deps import (
    SessionDep,
    StorefrontTenant,
    enforce_storefront_rate_limit,
    require_image_search_enabled,
)
from app.api.v1.chat_support import run_chat_turn
from app.core.config import get_settings
from app.integrations.image_embedder import ImageEmbedder, get_image_embedder
from app.schemas.chat import ChatImageForm, ChatResponse
from app.services import image_search_service
from app.services.image_prompt import build_image_turn_text
from app.services.image_validation import InvalidImageError, validate_image

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])

READ_CHUNK = 64 * 1024
MULTIPART_OVERHEAD = 64 * 1024
INVALID_IMAGE_STATUS = {
    "unsupported_format": status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
    "too_large_dimensions": 422,
    "corrupt": 422,
}
OPENAPI_BODY: dict[str, Any] = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["image", "customer_ref"],
                    "properties": {
                        "image": {"type": "string", "format": "binary"},
                        "message": {"type": "string", "maxLength": 2000},
                        "customer_ref": {"type": "string", "pattern": "^[A-Za-z0-9_-]{1,100}$"},
                        "conversation_id": {"type": "string", "format": "uuid"},
                    },
                }
            }
        },
    }
}


def _too_large() -> HTTPException:
    return HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Image is too large")


def _reject_oversized_request(request: Request, max_bytes: int) -> None:
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > max_bytes + MULTIPART_OVERHEAD:
        raise _too_large()


async def _read_capped(upload: UploadFile, max_bytes: int) -> bytes:
    body = bytearray()
    while chunk := await upload.read(READ_CHUNK):
        body.extend(chunk)
        if len(body) > max_bytes:
            raise _too_large()
    return bytes(body)


async def _parse_form(request: Request) -> tuple[ChatImageForm, UploadFile]:
    try:
        form = await request.form(max_files=1, max_fields=10)
    except Exception as exc:
        raise HTTPException(422, "Invalid multipart body") from exc
    upload = form.get("image")
    if not isinstance(upload, UploadFile):
        raise HTTPException(422, "An image file is required")
    fields = {key: form.get(key) for key in ("message", "customer_ref", "conversation_id")}
    try:
        parsed = ChatImageForm.model_validate(
            {k: v for k, v in fields.items() if isinstance(v, str) and v != ""}
        )
    except ValidationError as exc:
        raise HTTPException(422, "Invalid form fields") from exc
    return parsed, upload


@router.post("/chat/image", response_model=ChatResponse, openapi_extra=OPENAPI_BODY)
async def chat_with_image(
    request: Request,
    ctx: StorefrontTenant,
    session: SessionDep,
    runtime: ChatRuntime = Depends(get_chat_runtime),
    embedder: ImageEmbedder = Depends(get_image_embedder),
    _: None = Depends(enforce_storefront_rate_limit),
    __: None = Depends(require_image_search_enabled),
) -> ChatResponse:
    max_bytes = get_settings().max_image_upload_bytes
    _reject_oversized_request(request, max_bytes)
    form, upload = await _parse_form(request)
    try:
        data = await _read_capped(upload, max_bytes)
    finally:
        await upload.close()
    try:
        await asyncio.to_thread(validate_image, data)
    except InvalidImageError as exc:
        raise HTTPException(INVALID_IMAGE_STATUS[exc.kind], str(exc)) from exc

    try:
        embedding = await embedder.embed_image(data)
        matches = await image_search_service.search_similar_products(session, ctx.tenant_id, embedding)
    except Exception as exc:
        logger.exception("Image search failed")
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Image search is temporarily unavailable"
        ) from exc

    return await run_chat_turn(
        session=session,
        runtime=runtime,
        tenant_id=ctx.tenant_id,
        customer_ref=form.customer_ref,
        conversation_id=form.conversation_id,
        message=build_image_turn_text(form.message, matches),
    )
