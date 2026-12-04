from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import generate_key_pair, hash_secret
from app.models import ApiKey, Tenant


@dataclass(frozen=True)
class IssuedKeys:
    tenant: Tenant
    public_key: str
    secret_key: str


async def issue_tenant(
    session: AsyncSession,
    name: str,
    slug: str,
    *,
    contact_email: str | None = None,
    notes: str | None = None,
) -> IssuedKeys:
    """Adds a tenant and its first key pair to the session without committing."""
    tenant = Tenant(name=name, slug=slug, contact_email=contact_email, notes=notes)
    session.add(tenant)
    await session.flush()

    public_key, secret_key = generate_key_pair()
    session.add(
        ApiKey(tenant_id=tenant.id, public_key=public_key, secret_hash=hash_secret(secret_key))
    )
    await session.flush()
    await session.refresh(tenant)
    return IssuedKeys(tenant=tenant, public_key=public_key, secret_key=secret_key)


async def create_tenant_with_key(session: AsyncSession, name: str, slug: str) -> IssuedKeys:
    issued = await issue_tenant(session, name, slug)
    await session.commit()
    return issued
