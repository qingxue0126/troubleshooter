"""Validation domain models."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, Field, field_validator, model_validator

from app.domain.alert import AlertEvent
from app.domain.evidence import Evidence
from app.domain.historical_case import HistoricalCase
from app.domain.report import InvestigationReport
from app.domain.tool_result import ToolResult

_ERROR_CODE_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]*$")


class ValidationLayer(StrEnum):
    """Which validation layer produced an issue."""

    FORMAT = "FORMAT"
    RULE = "RULE"
    LLM = "LLM"


class ValidationIssue(BaseModel):
    """A single validation failure with structured correction guidance."""

    error_code: str
    field: str
    reason: str
    correction_instruction: str
    layer: ValidationLayer

    @field_validator("error_code")
    @classmethod
    def error_code_upper_snake(cls, value: str) -> str:
        if not _ERROR_CODE_PATTERN.match(value):
            msg = "error_code must be UPPER_SNAKE_CASE"
            raise ValueError(msg)
        return value


class ValidationResult(BaseModel):
    """Outcome of a format, rule, or LLM validation pass."""

    passed: bool
    issues: list[ValidationIssue] = Field(default_factory=list)

    @model_validator(mode="after")
    def passed_issues_consistency(self) -> Self:
        if self.passed and self.issues:
            msg = "passed=True requires issues to be empty"
            raise ValueError(msg)
        if not self.passed and not self.issues:
            msg = "passed=False requires at least one issue"
            raise ValueError(msg)
        return self


class ValidationContext(BaseModel):
    """Full context for validation — does not accept Markdown strings."""

    alert: AlertEvent
    report: InvestigationReport
    tool_results: list[ToolResult] = Field(default_factory=list)
    evidences: list[Evidence] = Field(default_factory=list)
    historical_cases: list[HistoricalCase] = Field(default_factory=list)
