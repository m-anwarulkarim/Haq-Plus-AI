"""Customer contact details: normalisation, keyed lookup hashes, encryption at rest and masking.

Plain values never leave this module except through `decrypt_*` helpers used by the owner API,
the admin "view PII" endpoint and the order push payload.
"""

import json
import re
from dataclasses import dataclass
from typing import Any

from app.core.crypto import decrypt, encrypt, keyed_hash
from app.models import Order
from app.models.order import PII_COLUMNS

BD_COUNTRY_CODE = "880"
MIN_PHONE_DIGITS = 7
MAX_ADDRESS_CHARS = 500
MASK_CHAR = "*"
_NON_DIGITS = re.compile(r"\D+")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_phone(raw: str | None) -> str | None:
    """Digits only; Bangladesh +880 / 880 / 00880 / leading 0 / bare 1XXXXXXXXX all compare equal."""
    if not raw:
        return None
    digits = _NON_DIGITS.sub("", raw)
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith(BD_COUNTRY_CODE) and len(digits) == 13:
        digits = "0" + digits[len(BD_COUNTRY_CODE) :]
    elif len(digits) == 10 and digits.startswith("1"):
        digits = "0" + digits
    return digits if len(digits) >= MIN_PHONE_DIGITS else None


def normalize_email(raw: str | None) -> str | None:
    candidate = (raw or "").strip().lower()
    return candidate if candidate and len(candidate) <= 320 and _EMAIL.match(candidate) else None


def phone_hash(raw: str | None) -> str | None:
    normalized = normalize_phone(raw)
    return keyed_hash(f"phone:{normalized}") if normalized else None


def email_hash(raw: str | None) -> str | None:
    normalized = normalize_email(raw)
    return keyed_hash(f"email:{normalized}") if normalized else None


def mask_phone(phone: str | None) -> str | None:
    if not phone:
        return None
    compact = phone.strip()
    if len(compact) <= 4:
        return MASK_CHAR * len(compact)
    return compact[:2] + MASK_CHAR * (len(compact) - 4) + compact[-2:]


def mask_email(email: str | None) -> str | None:
    if not email or "@" not in email:
        return MASK_CHAR * 3 if email else None
    local, _, domain = email.partition("@")
    return f"{local[:1]}{MASK_CHAR * 3}@{domain}"


def mask_name(name: str | None) -> str | None:
    if not name:
        return None
    return " ".join(f"{part[:1]}{MASK_CHAR * 3}" for part in name.split())


def mask_address(address: str | None, *, keep: int = 12) -> str | None:
    """Admin view: the first characters only."""
    if not address:
        return None
    return address[:keep] + "…" if len(address) > keep else address


def last_part_of_address(address: str | None) -> str | None:
    """Customer-facing view: only the last (area/city) part of the address."""
    if not address:
        return None
    parts = [part.strip() for part in address.split(",") if part.strip()]
    tail = parts[-1] if parts else address.strip()
    return f"…, {tail[-40:]}" if len(parts) > 1 else f"{MASK_CHAR * 3}{tail[-8:]}"


def _encode_address(line: str, parts: dict[str, Any] | None) -> str:
    return json.dumps({"line": line[:MAX_ADDRESS_CHARS], "parts": parts}, ensure_ascii=False)


def decode_address(stored: str | None) -> tuple[str | None, dict[str, Any] | None]:
    """(one-line address, structured parts) from the decrypted column value."""
    if not stored:
        return None, None
    try:
        data = json.loads(stored)
    except ValueError:
        return stored, None
    if not isinstance(data, dict):
        return stored, None
    return data.get("line"), data.get("parts")


@dataclass(frozen=True)
class Contact:
    name: str | None = None
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    address_parts: dict[str, Any] | None = None

    @property
    def has_any(self) -> bool:
        return any((self.name, self.phone, self.email, self.address))


def _enc(value: str | None) -> str | None:
    return encrypt(value) if value else None


def contact_columns(contact: Contact) -> dict[str, Any]:
    """Order column values for the PII a contact carries; only provided fields are present."""
    columns: dict[str, Any] = {}
    if contact.name:
        columns["customer_name_encrypted"] = encrypt(contact.name)
    if contact.phone:
        columns["customer_phone_encrypted"] = encrypt(contact.phone)
        columns["customer_phone_hash"] = phone_hash(contact.phone)
    if contact.email:
        columns["customer_email_encrypted"] = encrypt(contact.email)
        columns["customer_email_hash"] = email_hash(contact.email)
    if contact.address:
        columns["shipping_address_encrypted"] = encrypt(
            _encode_address(contact.address, contact.address_parts)
        )
    return columns


def apply_contact(order: Order, contact: Contact) -> None:
    for column, value in contact_columns(contact).items():
        setattr(order, column, value)


def _dec(value: str | None) -> str | None:
    return decrypt(value) if value else None


def read_contact(order: Order) -> Contact:
    """Decrypts everything the order holds (empty after erasure)."""
    line, parts = decode_address(_dec(order.shipping_address_encrypted))
    return Contact(
        name=_dec(order.customer_name_encrypted),
        phone=_dec(order.customer_phone_encrypted),
        email=_dec(order.customer_email_encrypted),
        address=line,
        address_parts=parts,
    )


def masked_contact(contact: Contact) -> Contact:
    return Contact(
        name=mask_name(contact.name),
        phone=mask_phone(contact.phone),
        email=mask_email(contact.email),
        address=mask_address(contact.address),
    )


def erase_values() -> dict[str, None]:
    """Column values that wipe every PII field and hash of an order."""
    return dict.fromkeys(PII_COLUMNS)


def contact_fields(order: Order, *, masked: bool) -> dict[str, str | None]:
    """The four contact fields of an order as API values (decrypted, optionally masked)."""
    contact = read_contact(order)
    if masked:
        contact = masked_contact(contact)
    return {
        "customer_name": contact.name,
        "customer_phone": contact.phone,
        "customer_email": contact.email,
        "shipping_address": contact.address,
    }
