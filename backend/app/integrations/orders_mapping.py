"""The validated shape of a tenant's orders mapping (the store's order feed / webhook payloads).

Same path syntax as the products mapping (dots, list indexes, `[]`). Unknown keys are rejected.
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.integrations.errors import IntegrationError
from app.integrations.mapping_spec import CurrencyCode, first_error
from app.integrations.path_types import FieldPath, RequiredPath

FulfillmentStatus = Literal["unfulfilled", "processing", "shipped", "delivered", "cancelled", "returned"]
PaymentStatus = Literal["unpaid", "paid", "partially_paid", "refunded"]
FULFILLMENT_VALUES = frozenset(FulfillmentStatus.__args__)  # type: ignore[attr-defined]
PAYMENT_VALUES = frozenset(PaymentStatus.__args__)  # type: ignore[attr-defined]
DEFAULT_FULFILLMENT: FulfillmentStatus = "processing"
DEFAULT_PAYMENT: PaymentStatus = "unpaid"
MAX_STATUS_MAP_ENTRIES = 50
MAX_DIVISOR = 1_000_000_000

StatusKey = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OrderItemsMapping(_Strict):
    path: RequiredPath
    product_id: FieldPath | None = None
    name: FieldPath = "name"
    quantity: FieldPath = "quantity"
    unit_price: FieldPath = "price"
    variant_id: FieldPath | None = None
    variant_label: FieldPath | None = None


class OrdersMappingSpec(_Strict):
    items_path: FieldPath = ""
    id: RequiredPath = "id"
    reference: FieldPath | None = None  # echo of the `reference` we sent when pushing a chat order
    status: FieldPath | None = None
    payment_status: FieldPath | None = None
    total: FieldPath = "total"
    currency: FieldPath | None = None
    default_currency: CurrencyCode = "BDT"
    price_divisor: float | None = Field(default=None, gt=0, le=MAX_DIVISOR)
    created_at: FieldPath | None = None
    updated_at: FieldPath | None = None
    customer_name: FieldPath | None = None
    customer_phone: FieldPath | None = None
    customer_email: FieldPath | None = None
    shipping_address: FieldPath | None = None
    tracking_number: FieldPath | None = None
    tracking_url: FieldPath | None = None
    items: OrderItemsMapping | None = None
    status_map: dict[StatusKey, FulfillmentStatus] = Field(default_factory=dict)
    payment_status_map: dict[StatusKey, PaymentStatus] = Field(default_factory=dict)

    @field_validator("status_map", "payment_status_map")
    @classmethod
    def _normalise_keys(cls, value: dict[str, Any]) -> dict[str, Any]:
        if len(value) > MAX_STATUS_MAP_ENTRIES:
            raise ValueError(f"at most {MAX_STATUS_MAP_ENTRIES} entries")
        return {key.casefold(): mapped for key, mapped in value.items()}


def resolve_orders_mapping(stored: dict[str, Any] | None) -> OrdersMappingSpec:
    """Runtime spec from a stored mapping; raises IntegrationError when it is missing or invalid."""
    if not stored:
        raise IntegrationError("No orders mapping is configured")
    try:
        return OrdersMappingSpec.model_validate(stored)
    except ValueError as exc:
        raise IntegrationError(f"The saved orders mapping is invalid: {first_error(exc)}") from exc


def dump_orders_mapping(spec: OrdersMappingSpec) -> dict[str, Any]:
    return spec.model_dump(mode="json", exclude_unset=True, exclude_none=True)


__all__ = [
    "FULFILLMENT_VALUES",
    "OrderItemsMapping",
    "OrdersMappingSpec",
    "dump_orders_mapping",
    "resolve_orders_mapping",
]
