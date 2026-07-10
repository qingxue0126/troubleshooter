"""Historical case domain models."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class HistoricalCase(BaseModel):
    """A stored historical investigation case for retrieval and reference.

    Note: ``root_cause`` describes the historical case conclusion only and
    must not be treated as the root cause of the current alert.
    """

    case_id: str
    service_name: str
    alert_type: str
    fingerprint: str
    symptom: str
    error_pattern: str
    metric_features: str
    root_cause: str
    resolution: str
    source_document: str
    retrieval_score: float = Field(default=0.0, ge=0.0, le=1.0)

    @field_validator(
        "case_id",
        "service_name",
        "alert_type",
        "fingerprint",
        "symptom",
        "error_pattern",
        "metric_features",
        "root_cause",
        "resolution",
        "source_document",
        mode="before",
    )
    @classmethod
    def require_non_blank(cls, value: object) -> str:
        if not isinstance(value, str):
            msg = "Expected a string value"
            raise TypeError(msg)
        stripped = value.strip()
        if not stripped:
            msg = "Field must not be blank"
            raise ValueError(msg)
        return stripped
