import re
import unicodedata
from datetime import datetime
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.widget_settings import HEX_COLOR_PATTERN

Position = Literal["right", "left"]
Language = Literal["auto", "en", "bn"]
Theme = Literal["solid", "gradient"]

MAX_LOGO_URL = 500
_WHITESPACE_CONTROLS = {"\n", "\r", "\t", "\v", "\f"}
_HEX = re.compile(HEX_COLOR_PATTERN)


def clean_text(value: Any) -> Any:
    """Strips, turns line breaks into spaces, drops other control characters; blank becomes None."""
    if not isinstance(value, str):
        return value
    kept = (
        " " if char in _WHITESPACE_CONTROLS else char
        for char in value
        if char in _WHITESPACE_CONTROLS or unicodedata.category(char) != "Cc"
    )
    return "".join(kept).strip() or None


def _check_https_url(value: str) -> str:
    if len(value) != len(value.strip()) or any(c.isspace() or unicodedata.category(c) == "Cc" for c in value):
        raise ValueError("must not contain whitespace")
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.hostname or "@" in parts.netloc:
        raise ValueError("must be an absolute https:// URL")
    return value


class WidgetSettingsIn(BaseModel):
    """Full replace: a missing or null field goes back to its default."""

    model_config = ConfigDict(extra="forbid")

    primary_color: str | None = Field(default=None, description="#rrggbb")
    accent_color: str | None = Field(default=None, description="#rrggbb")
    title: str | None = Field(default=None, max_length=60)
    greeting_en: str | None = Field(default=None, max_length=300)
    greeting_bn: str | None = Field(default=None, max_length=300)
    launcher_label: str | None = Field(default=None, max_length=40)
    position: Position | None = None
    logo_url: str | None = Field(default=None, max_length=MAX_LOGO_URL, description="https:// only")
    default_language: Language | None = None
    theme: Theme | None = None
    require_name: bool | None = None
    require_phone: bool | None = None
    require_email: bool | None = None
    lead_fields_locked: bool | None = None

    @field_validator("title", "greeting_en", "greeting_bn", "launcher_label", mode="before")
    @classmethod
    def _clean(cls, value: Any) -> Any:
        return clean_text(value)

    @field_validator("primary_color", "accent_color", mode="before")
    @classmethod
    def _normalise_color(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        color = value.strip()
        if not _HEX.match(color):
            raise ValueError("must be a #rrggbb colour")
        return color.lower()

    @field_validator("logo_url", mode="before")
    @classmethod
    def _blank_logo(cls, value: Any) -> Any:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("logo_url")
    @classmethod
    def _https_logo(cls, value: str | None) -> str | None:
        return None if value is None else _check_https_url(value)


class WidgetDefaults(BaseModel):
    """What the widget shows when the owner leaves a text empty."""

    title: str
    greeting_en: str
    greeting_bn: str


class WidgetSettingsOut(BaseModel):
    primary_color: str
    accent_color: str
    title: str | None
    greeting_en: str | None
    greeting_bn: str | None
    launcher_label: str | None
    position: Position
    logo_url: str | None
    default_language: Language
    theme: Theme
    require_name: bool
    require_phone: bool
    require_email: bool
    lead_fields_locked: bool
    updated_at: datetime | None
    warnings: list[str]
    defaults: WidgetDefaults


class WidgetGreeting(BaseModel):
    en: str
    bn: str


class WidgetColors(BaseModel):
    primary: str
    accent: str


class WidgetLeadFields(BaseModel):
    require_name: bool
    require_phone: bool
    require_email: bool


class PublicWidgetConfig(BaseModel):
    """Everything the storefront widget may know; nothing private, no ids."""

    title: str
    greeting: WidgetGreeting
    launcher_label: str | None
    position: Position
    logo_url: str | None
    default_language: Language
    theme: Theme
    colors: WidgetColors
    lead_fields: WidgetLeadFields
    chat_enabled: bool
    image_search_enabled: bool
