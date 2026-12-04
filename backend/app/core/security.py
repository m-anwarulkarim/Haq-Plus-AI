import hashlib
import secrets

PUBLIC_KEY_PREFIX = "pk_"
SECRET_KEY_PREFIX = "sk_"  # noqa: S105 - a public key-format prefix, not a credential


def generate_key_pair() -> tuple[str, str]:
    public_key = f"{PUBLIC_KEY_PREFIX}{secrets.token_urlsafe(18)}"
    secret_key = f"{SECRET_KEY_PREFIX}{secrets.token_urlsafe(32)}"
    return public_key, secret_key


def hash_secret(secret_key: str) -> str:
    # Secrets are 256-bit random values, so a fast unsalted hash is sufficient and allows indexed lookup.
    return hashlib.sha256(secret_key.encode()).hexdigest()
