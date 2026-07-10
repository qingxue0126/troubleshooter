"""Tool execution result domain models."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Self

from pydantic import BaseModel, Field, field_validator, model_validator


class ToolStatus(StrEnum):
    """Status of a tool execution."""

    SUCCESS = "SUCCESS"
    TIMEOUT = "TIMEOUT"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class ToolResult(BaseModel):
    """Structured result from a read-only tool invocation."""

    tool_name: str
    status: ToolStatus
    message: str
    data: dict[str, Any] | list[Any] | None = None
    started_at: datetime
    finished_at: datetime
    duration_ms: int
    evidence_ids: list[str] = Field(default_factory=list)

    @field_validator("tool_name", mode="before")
    @classmethod
    def tool_name_not_blank(cls, value: object) -> str:
        if not isinstance(value, str):
            msg = "tool_name must be a string"
            raise TypeError(msg)
        stripped = value.strip()
        if not stripped:
            msg = "tool_name must not be blank"
            raise ValueError(msg)
        return stripped

    @field_validator("started_at", "finished_at")
    @classmethod
    def require_timezone_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            msg = "datetime must be timezone-aware"
            raise ValueError(msg)
        return value

    @field_validator("duration_ms")
    @classmethod
    def duration_non_negative(cls, value: int) -> int:
        if value < 0:
            msg = "duration_ms must be >= 0"
            raise ValueError(msg)
        return value

    @field_validator("evidence_ids")
    @classmethod
    def deduplicate_evidence_ids(cls, value: list[str]) -> list[str]:
        seen: set[str] = set()
        deduped: list[str] = []
        for item in value:
            if item not in seen:
                seen.add(item)
                deduped.append(item)
        return deduped

    @model_validator(mode="after")
    def finished_not_before_started(self) -> Self:
        if self.finished_at < self.started_at:
            msg = "finished_at must be >= started_at"
            raise ValueError(msg)
        return self
