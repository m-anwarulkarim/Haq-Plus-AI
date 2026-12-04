import hashlib
import hmac
from functools import lru_cache

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.config import get_settings

PII_HASH_PURPOSE = b"haqplus/pii-lookup-hash/v1"


@lru_cache
def _fernet() -> Fernet:
    return Fernet(get_settings().encryption_key.encode())


def encrypt(plaintext: str) -> str:
    return _fernet().encrypt(plaintext.encode()).decode()


def decrypt(ciphertext: str) -> str:
    return _fernet().decrypt(ciphertext.encode()).decode()


@lru_cache
def _derived_key(purpose: bytes) -> bytes:
    """A key bound to one purpose, derived from ENCRYPTION_KEY so the raw key is never used for HMAC."""
    return HKDF(
        algorithm=hashes.SHA256(), length=32, salt=None, info=purpose
    ).derive(get_settings().encryption_key.encode())


def keyed_hash(value: str, purpose: bytes = PII_HASH_PURPOSE) -> str:
    """Deterministic keyed HMAC-SHA256 hex digest, for equality lookups on encrypted values."""
    return hmac.new(_derived_key(purpose), value.encode(), hashlib.sha256).hexdigest()


def hashes_match(left: str | None, right: str | None) -> bool:
    return bool(left) and bool(right) and hmac.compare_digest(str(left).encode(), str(right).encode())
