import uuid

from fastapi import APIRouter, Response, status

from app.api.deps import SessionDep
from app.schemas.admin.keys import KeyCreate, KeyIssued, KeyOut, KeyUpdate
from app.services.admin import keys as key_admin

router = APIRouter(tags=["admin"])


@router.get("/tenants/{tenant_id}/keys", response_model=list[KeyOut])
async def list_keys(tenant_id: uuid.UUID, session: SessionDep) -> list[KeyOut]:
    return [KeyOut.model_validate(key) for key in await key_admin.list_keys(session, tenant_id)]


@router.post(
    "/tenants/{tenant_id}/keys", response_model=KeyIssued, status_code=status.HTTP_201_CREATED
)
async def create_key(tenant_id: uuid.UUID, body: KeyCreate, session: SessionDep) -> KeyIssued:
    key, secret_key = await key_admin.create_key(session, tenant_id, body)
    return KeyIssued(key=KeyOut.model_validate(key), secret_key=secret_key)


@router.patch("/keys/{key_id}", response_model=KeyOut)
async def update_key(key_id: uuid.UUID, body: KeyUpdate, session: SessionDep) -> KeyOut:
    return KeyOut.model_validate(await key_admin.update_key(session, key_id, body))


@router.delete("/keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_key(key_id: uuid.UUID, session: SessionDep) -> Response:
    await key_admin.delete_key(session, key_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/keys/{key_id}/rotate", response_model=KeyIssued)
async def rotate_key(key_id: uuid.UUID, session: SessionDep) -> KeyIssued:
    key, secret_key = await key_admin.rotate_key(session, key_id)
    return KeyIssued(key=KeyOut.model_validate(key), secret_key=secret_key)
