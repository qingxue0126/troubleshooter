"""Investigation status, timeline, and persistence snapshot models."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Self

from pydantic import BaseModel, Field, field_validator, model_validator

from app.domain.alert import AlertEvent
from app.domain.evidence import Evidence
from app.domain.historical_case import HistoricalCase
from app.domain.report import InvestigationReport
from app.domain.strategy import InvestigationPlan, InvestigationStrategy, ToolCall
from app.domain.tool_result import ToolResult
from app.domain.validation import ValidationIssue, ValidationResult


class InvestigationStatus(StrEnum):
    """Lifecycle status of an investigation."""

    RECEIVED = "RECEIVED"
    VALIDATING = "VALIDATING"
    NORMALIZING = "NORMALIZING"
    SEARCHING_CASES = "SEARCHING_CASES"
    PLANNING = "PLANNING"
    QUERYING_TOOLS = "QUERYING_TOOLS"
    REVIEWING_RESULTS = "REVIEWING_RESULTS"
    AGGREGATING = "AGGREGATING"
    GENERATING_REPORT = "GENERATING_REPORT"
    VALIDATING_REPORT = "VALIDATING_REPORT"
    RETRYING = "RETRYING"
    COMPLETED = "COMPLETED"
    EXHAUSTED = "EXHAUSTED"
    FAILED = "FAILED"


TERMINAL_INVESTIGATION_STATUSES: frozenset[InvestigationStatus] = frozenset(
    {
        InvestigationStatus.COMPLETED,
        InvestigationStatus.EXHAUSTED,
        InvestigationStatus.FAILED,
    }
)


class CaseMatchType(StrEnum):
    """How historical cases were matched for this investigation."""

    EXACT = "EXACT"
    HYBRID = "HYBRID"
    NONE = "NONE"


class TimelineEventType(StrEnum):
    """Types of events recorded on the investigation timeline."""

    ALERT_RECEIVED = "ALERT_RECEIVED"
    ENV_NORMALIZED = "ENV_NORMALIZED"
    FINGERPRINT_GENERATED = "FINGERPRINT_GENERATED"
    CASE_EXACT_HIT = "CASE_EXACT_HIT"
    CASE_HYBRID_SEARCH = "CASE_HYBRID_SEARCH"
    STRATEGY_LOADED = "STRATEGY_LOADED"
    PLAN_CREATED = "PLAN_CREATED"
    TOOL_STARTED = "TOOL_STARTED"
    TOOL_COMPLETED = "TOOL_COMPLETED"
    TOOL_TIMEOUT = "TOOL_TIMEOUT"
    TOOL_FAILED = "TOOL_FAILED"
    REVIEW_COMPLETED = "REVIEW_COMPLETED"
    REPORT_GENERATED = "REPORT_GENERATED"
    FORMAT_VALIDATION = "FORMAT_VALIDATION"
    FORMAT_DEGRADED = "FORMAT_DEGRADED"
    CONTENT_VALIDATION = "CONTENT_VALIDATION"
    RETRY = "RETRY"
    COMPLETED = "COMPLETED"
    EXHAUSTED = "EXHAUSTED"
    FAILED = "FAILED"


class TimelineEvent(BaseModel):
    """A single event on the investigation timeline."""

    event_type: TimelineEventType
    timestamp: datetime
    summary: str
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("timestamp")
    @classmethod
    def timestamp_timezone_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            msg = "timestamp must be timezone-aware"
            raise ValueError(msg)
        return value

    @field_validator("summary", mode="before")
    @classmethod
    def summary_not_blank(cls, value: object) -> str:
        if not isinstance(value, str):
            msg = "summary must be a string"
            raise TypeError(msg)
        stripped = value.strip()
        if not stripped:
            msg = "summary must not be blank"
            raise ValueError(msg)
        return stripped


class InvestigationSnapshot(BaseModel):
    """Persistable snapshot of an investigation — LangGraph TypedDict comes in phase 6."""

    investigation_id: str
    alert: AlertEvent
    normalized_environment: str | None = None
    fingerprint: str | None = None
    case_match_type: CaseMatchType = CaseMatchType.NONE
    exact_case: HistoricalCase | None = None
    retrieved_cases: list[HistoricalCase] = Field(default_factory=list)
    matched_strategy: InvestigationStrategy | None = None
    investigation_plan: InvestigationPlan | None = None
    planned_tool_calls: list[ToolCall] = Field(default_factory=list)
    executed_tool_names: list[str] = Field(default_factory=list)
    tool_results: list[ToolResult] = Field(default_factory=list)
    evidences: list[Evidence] = Field(default_factory=list)
    draft_report: InvestigationReport | None = None
    rendered_report: str | None = None
    format_validation_result: ValidationResult | None = None
    content_validation_result: ValidationResult | None = None
    validation_feedback: list[ValidationIssue] = Field(default_factory=list)
    format_retry_count: int = 0
    content_retry_count: int = 0
    status: InvestigationStatus = InvestigationStatus.RECEIVED
    requires_human_review: bool = False
    started_at: datetime
    finished_at: datetime | None = None
    timeline: list[TimelineEvent] = Field(default_factory=list)

    @field_validator("investigation_id", mode="before")
    @classmethod
    def investigation_id_not_blank(cls, value: object) -> str:
        if not isinstance(value, str):
            msg = "investigation_id must be a string"
            raise TypeError(msg)
        stripped = value.strip()
        if not stripped:
            msg = "investigation_id must not be blank"
            raise ValueError(msg)
        return stripped

    @field_validator("started_at", "finished_at")
    @classmethod
    def datetime_timezone_aware(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            msg = "datetime must be timezone-aware"
            raise ValueError(msg)
        return value

    @field_validator("format_retry_count", "content_retry_count")
    @classmethod
    def retry_counts_non_negative(cls, value: int) -> int:
        if value < 0:
            msg = "retry counts must be >= 0"
            raise ValueError(msg)
        return value

    @model_validator(mode="after")
    def validate_terminal_constraints(self) -> Self:
        if self.status in TERMINAL_INVESTIGATION_STATUSES and self.finished_at is None:
            msg = f"status={self.status} requires finished_at"
            raise ValueError(msg)
        if self.status == InvestigationStatus.EXHAUSTED and not self.requires_human_review:
            msg = "EXHAUSTED status requires requires_human_review=True"
            raise ValueError(msg)
        return self
