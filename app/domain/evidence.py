"""Evidence domain models."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Self

from pydantic import BaseModel, Field, field_validator, model_validator


class EvidenceSource(StrEnum):
    """Origin system of an evidence item."""

    LOG = "LOG"
    METRIC = "METRIC"
    TRACE = "TRACE"
    HISTORY = "HISTORY"


class EvidenceType(StrEnum):
    """Nature of the evidence relative to the current investigation."""

    REALTIME = "REALTIME"
    HISTORICAL = "HISTORICAL"
    DERIVED = "DERIVED"


class Evidence(BaseModel):
    """A single piece of investigation evidence."""

    evidence_id: str
    source: EvidenceSource
    evidence_type: EvidenceType
    summary: str
    raw_reference: str | None = None
    observed_at: datetime | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    metadata: dict[str, Any] = Field(default_factory=dict)
    supporting_evidence_ids: list[str] = Field(default_factory=list)

    @field_validator("evidence_id", "summary", mode="before")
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

    @field_validator("observed_at")
    @classmethod
    def observed_at_timezone_aware(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            msg = "observed_at must be timezone-aware when provided"
            raise ValueError(msg)
        return value

    @field_validator("supporting_evidence_ids")
    @classmethod
    def deduplicate_supporting_ids(cls, value: list[str]) -> list[str]:
        seen: set[str] = set()
        deduped: list[str] = []
        for item in value:
            if item not in seen:
                seen.add(item)
                deduped.append(item)
        return deduped

    @model_validator(mode="after")
    def validate_source_type_consistency(self) -> Self:
        if self.source == EvidenceSource.HISTORY:
            if self.evidence_type != EvidenceType.HISTORICAL:
                msg = "HISTORY source requires evidence_type=HISTORICAL"
                raise ValueError(msg)
        elif self.evidence_type == EvidenceType.HISTORICAL:
            msg = "HISTORICAL evidence_type requires source=HISTORY"
            raise ValueError(msg)

        if self.evidence_type == EvidenceType.REALTIME:
            if self.source not in {
                EvidenceSource.LOG,
                EvidenceSource.METRIC,
                EvidenceSource.TRACE,
            }:
                msg = "REALTIME evidence must come from LOG, METRIC, or TRACE"
                raise ValueError(msg)
            if self.observed_at is None:
                msg = "REALTIME evidence requires observed_at"
                raise ValueError(msg)

        if self.evidence_type == EvidenceType.DERIVED and not self.supporting_evidence_ids:
            msg = "DERIVED evidence requires at least one supporting_evidence_id"
            raise ValueError(msg)

        return self
