"""Async RFC 8291 (aes128gcm) + RFC 8292 (VAPID ES256) Web Push encryption and delivery."""

import base64
import json
import os
import struct
import time
from typing import Literal
from urllib.parse import urlparse

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(raw: str) -> bytes:
    cleaned = raw.strip().replace("+", "-").replace("/", "_")
    pad = "=" * ((4 - len(cleaned) % 4) % 4)
    return base64.urlsafe_b64decode(cleaned + pad)


def generate_vapid_keypair() -> tuple[str, str]:
    """Generate a URL-safe base64 (public_key, private_key) pair on P-256 for VAPID."""
    priv = ec.generate_private_key(ec.SECP256R1())
    pub_bytes = priv.public_key().public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint,
    )
    priv_bytes = priv.private_numbers().private_value.to_bytes(32, "big")
    return _b64url_encode(pub_bytes), _b64url_encode(priv_bytes)


def _load_vapid_private_key(private_key_b64: str) -> ec.EllipticCurvePrivateKey:
    raw = _b64url_decode(private_key_b64)
    if len(raw) != 32:
        raise ValueError("VAPID private key must decode to 32 bytes")
    return ec.derive_private_key(int.from_bytes(raw, "big"), ec.SECP256R1())


def _create_vapid_jwt(endpoint: str, vapid_private_b64: str, subject: str) -> str:
    parsed = urlparse(endpoint)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    header = _b64url_encode(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    payload = _b64url_encode(
        json.dumps(
            {
                "aud": origin,
                "exp": int(time.time()) + 43200,
                "sub": subject or "mailto:support@haqplus.com",
            },
            separators=(",", ":"),
        ).encode()
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    priv = _load_vapid_private_key(vapid_private_b64)
    der_sig = priv.sign(signing_input, ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der_sig)
    raw_sig = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    return f"{header}.{payload}.{_b64url_encode(raw_sig)}"


def encrypt_web_push_payload(payload_bytes: bytes, p256dh_b64: str, auth_b64: str) -> bytes:
    """Encrypt Web Push payload using RFC 8291 + RFC 8188 (aes128gcm)."""
    ua_public_bytes = _b64url_decode(p256dh_b64)
    auth_secret = _b64url_decode(auth_b64)
    ua_public_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public_bytes)

    as_private = ec.generate_private_key(ec.SECP256R1())
    as_public_bytes = as_private.public_key().public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint,
    )
    salt = os.urandom(16)
    ecdh_secret = as_private.exchange(ec.ECDH(), ua_public_key)

    key_info = b"WebPush: info\x00" + ua_public_bytes + as_public_bytes
    ikm = HKDF(algorithm=hashes.SHA256(), length=32, salt=auth_secret, info=key_info).derive(ecdh_secret)
    cek = HKDF(
        algorithm=hashes.SHA256(),
        length=16,
        salt=salt,
        info=b"Content-Encoding: aes128gcm\x00",
    ).derive(ikm)
    nonce = HKDF(
        algorithm=hashes.SHA256(),
        length=12,
        salt=salt,
        info=b"Content-Encoding: nonce\x00",
    ).derive(ikm)

    padded = payload_bytes + b"\x02"
    ciphertext = AESGCM(cek).encrypt(nonce, padded, None)
    header = salt + struct.pack(">I", 4096) + bytes([len(as_public_bytes)]) + as_public_bytes
    return header + ciphertext


PushResult = Literal["sent", "gone", "failed"]


async def send_web_push(
    *,
    endpoint: str,
    p256dh: str,
    auth: str,
    payload: dict,
    vapid_public_key: str,
    vapid_private_key: str,
    vapid_subject: str = "mailto:support@haqplus.com",
    ttl: int = 60,
) -> PushResult:
    """Send a high-urgency Web Push message to a single browser subscription."""
    try:
        parsed = urlparse(endpoint)
        if parsed.scheme != "https" or not parsed.netloc:
            return "failed"

        raw_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        encrypted = encrypt_web_push_payload(raw_json, p256dh, auth)
        jwt_token = _create_vapid_jwt(endpoint, vapid_private_key, vapid_subject)

        headers = {
            "Authorization": f"vapid t={jwt_token}, k={vapid_public_key.strip()}",
            "Content-Encoding": "aes128gcm",
            "Content-Type": "application/octet-stream",
            "TTL": str(ttl),
            "Urgency": "high",
        }
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(endpoint, content=encrypted, headers=headers)
        if 200 <= resp.status_code < 300:
            return "sent"
        if resp.status_code in (404, 410):
            return "gone"
        return "failed"
    except Exception:
        return "failed"
