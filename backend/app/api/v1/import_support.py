"""HTTP plumbing for product file uploads, shared by the tenant and admin routers."""

import json
import uuid

from fastapi import HTTPException, UploadFile, status
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.integrations.errors import IntegrationError
from app.integrations.mapping_spec import MappingSpec
from app.integrations.parsers import FORMATS
from app.schemas.integration import SyncResultOut
from app.services import product_import

READ_CHUNK = 64 * 1024
EXTENSION_FORMATS = {"json": "json", "csv": "csv", "tsv": "csv", "xml": "xml"}


async def read_upload(file: UploadFile, max_bytes: int) -> bytes:
    body = bytearray()
    while chunk := await file.read(READ_CHUNK):
        body.extend(chunk)
        if len(body) > max_bytes:
            raise HTTPException(
                status.HTTP_413_CONTENT_TOO_LARGE, f"File is larger than {max_bytes} bytes"
            )
    if not body:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "The file is empty")
    return bytes(body)


def parse_mapping_form(text: str | None) -> MappingSpec | None:
    if not text or not text.strip():
        return None
    try:
        return MappingSpec.model_validate(json.loads(text))
    except (ValueError, ValidationError) as exc:
        detail = f"Invalid mapping: {str(exc).splitlines()[0][:200]}"
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail) from exc


def resolve_format(explicit: str | None, filename: str | None) -> str | None:
    """Explicit form value, else the file extension, else None (the saved format applies)."""
    if explicit:
        if explicit.lower() not in FORMATS:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "format must be json, csv or xml")
        return explicit.lower()
    extension = (filename or "").rsplit(".", 1)[-1].lower() if "." in (filename or "") else ""
    return EXTENSION_FORMATS.get(extension)


async def run_upload(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    file: UploadFile,
    mapping: str | None,
    response_format: str | None,
    replace: bool,
) -> SyncResultOut:
    spec = parse_mapping_form(mapping)
    fmt = resolve_format(response_format, file.filename)
    data = await read_upload(file, get_settings().max_import_bytes)
    try:
        return await product_import.import_bytes(
            session, tenant_id, data, response_format=fmt, mapping=spec, replace=replace
        )
    except IntegrationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
