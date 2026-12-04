"""The validated shape of a tenant's product mapping (v2, backward compatible with v1).

v1 mappings only used items_path/id/name/price/description/image_url; all other keys are
optional and default to "not mapped" (a value is never guessed).
"""

from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.integrations.errors import IntegrationError
from app.integrations.path_types import FieldPath, RequiredPath

DEFAULT_TRUE_VALUES: tuple[bool | str, ...] = (
    True, "true", "1", "yes", "instock", "in_stock", "available",
)
MAX_ATTRIBUTES = 30
MAX_TRUE_VALUES = 30
MAX_OPTIONS = 10
MAX_DIVISOR = 1_000_000_000


def _upper(value: str) -> str:
    return value.upper()


CurrencyCode = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z]{3}$"), AfterValidator(_upper)
]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class VariantMapping(_Strict):
    path: RequiredPath
    id: FieldPath | None = None
    sku: FieldPath | None = None
    title: FieldPath | None = None
    price: FieldPath | None = None
    stock: FieldPath | None = None
    in_stock: FieldPath | None = None
    image_url: FieldPath | None = None
    # label -> path inside the variant, OR a path to a dict ({"size": "M"}) / a list of
    # {name, value} pairs (keys configurable below).
    options: dict[Label, RequiredPath] | RequiredPath | None = None
    option_name: FieldPath = "name"
    option_value: FieldPath = "value"

    @model_validator(mode="after")
    def _bound_options(self) -> "VariantMapping":
        if isinstance(self.options, dict) and len(self.options) > MAX_OPTIONS:
            raise ValueError(f"at most {MAX_OPTIONS} option labels")
        return self


class CategoryFeedMapping(_Strict):
    """How to read the optional separate categories feed (`categories_url`)."""

    items_path: FieldPath = ""
    id: RequiredPath = "id"
    name: RequiredPath = "name"
    parent: FieldPath | None = None


class MappingSpec(_Strict):
    items_path: FieldPath = ""
    id: RequiredPath = "id"
    name: RequiredPath = "name"
    price: RequiredPath = "price"
    description: FieldPath = "description"
    image_url: FieldPath = "image_url"

    price_divisor: float | None = Field(default=None, gt=0, le=MAX_DIVISOR)
    currency: FieldPath | None = None
    default_currency: CurrencyCode = "BDT"
    compare_at_price: FieldPath | None = None
    sku: FieldPath | None = None
    brand: FieldPath | None = None
    url: FieldPath | None = None
    tags: FieldPath | None = None
    stock: FieldPath | None = None
    in_stock: FieldPath | None = None
    in_stock_true_values: list[bool | str | int] = Field(
        default_factory=lambda: list(DEFAULT_TRUE_VALUES), max_length=MAX_TRUE_VALUES
    )
    categories: FieldPath | None = None
    category_id: FieldPath | None = None
    category_name: FieldPath | None = None
    category_parent: FieldPath | None = None
    images: FieldPath | None = None
    attributes: dict[Label, RequiredPath] | None = None
    updated_at: FieldPath | None = None
    variants: VariantMapping | None = None
    category_feed: CategoryFeedMapping | None = None

    @model_validator(mode="after")
    def _bound_attributes(self) -> "MappingSpec":
        if self.attributes and len(self.attributes) > MAX_ATTRIBUTES:
            raise ValueError(f"at most {MAX_ATTRIBUTES} attributes")
        return self


def resolve_mapping(stored: dict[str, Any] | None) -> MappingSpec:
    """Builds the runtime spec from a stored mapping; unknown legacy keys are ignored."""
    known = MappingSpec.model_fields.keys()
    cleaned = {key: value for key, value in (stored or {}).items() if key in known}
    try:
        return MappingSpec.model_validate(cleaned)
    except ValueError as exc:
        raise IntegrationError(f"The saved field mapping is invalid: {first_error(exc)}") from exc


def first_error(exc: ValueError) -> str:
    errors = getattr(exc, "errors", None)
    if not callable(errors):
        return str(exc)[:200]
    first = errors()[0]
    return f"{'.'.join(map(str, first['loc']))}: {first['msg']}"[:200]


def dump_mapping(spec: MappingSpec) -> dict[str, Any]:
    """What gets stored: only the keys the tenant actually set."""
    return spec.model_dump(mode="json", exclude_unset=True, exclude_none=True)
