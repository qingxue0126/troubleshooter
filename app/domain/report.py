"""Investigation report domain models."""

from __future__ import annotations

from enum import StrEnum
from typing import Self

from pydantic import BaseModel, Field, field_validator, model_validator


class ConfidenceLevel(StrEnum):
    """Confidence level for investigation conclusions."""

    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class UrgencyLevel(StrEnum):
    """Urgency level for the investigated alert."""

    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class MetricRow(BaseModel):
    """Structured metric data row referenced by evidence."""

    metric_name: str
    value: float | int | str
    unit: str | None = None
    time_range: str
    evidence_id: str

    @field_validator("metric_name", "time_range", "evidence_id", mode="before")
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


class InvestigationReport(BaseModel):
    """Structured investigation report — Markdown rendering is handled separately."""

    phenomenon: str
    investigation_path: list[str]
    metric_data: list[MetricRow] = Field(default_factory=list)
    key_evidence: list[str]
    root_cause: str
    impact_scope: str
    urgency: UrgencyLevel
    confidence: ConfidenceLevel
    remediation: list[str]
    conclusion: str
    requires_human_confirmation: bool = True

    @field_validator(
        "phenomenon",
        "root_cause",
        "impact_scope",
        "conclusion",
        mode="before",
    )
    @classmethod
    def core_text_not_blank(cls, value: object) -> str:
        if not isinstance(value, str):
            msg = "Expected a string value"
            raise TypeError(msg)
        stripped = value.strip()
        if not stripped:
            msg = "Field must not be blank"
            raise ValueError(msg)
        return stripped

    @field_validator("investigation_path")
    @classmethod
    def investigation_path_not_empty(cls, value: list[str]) -> list[str]:
        if not value:
            msg = "investigation_path must not be empty"
            raise ValueError(msg)
        return value

    @field_validator("remediation")
    @classmethod
    def remediation_not_empty(cls, value: list[str]) -> list[str]:
        if not value:
            msg = "remediation must not be empty"
            raise ValueError(msg)
        return value

    @field_validator("key_evidence")
    @classmethod
    def key_evidence_not_empty_and_deduped(cls, value: list[str]) -> list[str]:
        if not value:
            msg = "key_evidence must not be empty"
            raise ValueError(msg)
        seen: set[str] = set()
        deduped: list[str] = []
        for item in value:
            if item not in seen:
                seen.add(item)
                deduped.append(item)
        return deduped

    @model_validator(mode="after")
    def human_confirmation_required(self) -> Self:
        if not self.requires_human_confirmation:
            msg = "requires_human_confirmation must be true"
            raise ValueError(msg)
        return self
