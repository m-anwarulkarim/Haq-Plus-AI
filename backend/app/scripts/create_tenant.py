import argparse
import asyncio

from app.db.session import SessionFactory, engine
from app.services.tenant_service import create_tenant_with_key


async def _run(name: str, slug: str) -> None:
    async with SessionFactory() as session:
        issued = await create_tenant_with_key(session, name, slug)
    await engine.dispose()
    print(f"Tenant:      {issued.tenant.name} ({issued.tenant.id})")  # noqa: T201
    print(f"Public key:  {issued.public_key}")  # noqa: T201
    print(f"Secret key:  {issued.secret_key}")  # noqa: T201
    print("Store the secret key now; it cannot be shown again.")  # noqa: T201


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a tenant and its first API key pair")
    parser.add_argument("name")
    parser.add_argument("slug")
    args = parser.parse_args()
    asyncio.run(_run(args.name, args.slug))


if __name__ == "__main__":
    main()
