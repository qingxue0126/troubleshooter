"""Alert domain models."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class AlertSeverity(StrEnum):
    """Alert severity levels."""

    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class AlertEvent(BaseModel):
    """Incoming alert event for investigation."""

    event_id: str
    service_name: str
    alert_type: str
    severity: AlertSeverity
    environment: str
    endpoint: str | None = None
    trace_id: str | None = None
    error_message: str
    occurred_at: datetime
    labels: dict[str, str] = Field(default_factory=dict)

    @field_validator(
        "event_id",
        "service_name",
        "alert_type",
        "environment",
        "error_message",
        mode="before",
    )
    @classmethod
    def strip_and_require_non_blank(cls, value: object) -> str:
        if not isinstance(value, str):
            msg = "Expected a string value"
            raise TypeError(msg)
        stripped = value.strip()
        if not stripped:
            msg = "Field must not be blank"
            raise ValueError(msg)
        return stripped

    @field_validator("endpoint", "trace_id", mode="before")
    @classmethod
    def strip_optional_strings(cls, value: object | None) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            msg = "Expected a string value or None"
            raise TypeError(msg)
        stripped = value.strip()
        return stripped or None

    @field_validator("occurred_at")
    @classmethod
    def require_timezone_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            msg = "occurred_at must be timezone-aware"
            raise ValueError(msg)
        return value

    @field_validator("endpoint")
    @classmethod
    def endpoint_must_start_with_slash(cls, value: str | None) -> str | None:
        if value is not None and not value.startswith("/"):
            msg = "endpoint must start with '/' when provided"
            raise ValueError(msg)
        return value
