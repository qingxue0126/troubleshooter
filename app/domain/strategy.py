"""Investigation strategy and plan domain models."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Self

from pydantic import BaseModel, Field, field_validator, model_validator


class ToolRound(StrEnum):
    """Which investigation round a tool call belongs to."""

    FIRST = "FIRST"
    SUPPLEMENTARY = "SUPPLEMENTARY"


class TracePolicy(StrEnum):
    """When trace queries are recommended by a strategy."""

    ALWAYS = "ALWAYS"
    CONDITIONAL = "CONDITIONAL"
    NEVER = "NEVER"


class ToolCall(BaseModel):
    """A planned or executed tool invocation."""

    tool_name: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    round: ToolRound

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


class InvestigationStrategy(BaseModel):
    """YAML-loaded investigation strategy for an alert type."""

    strategy_id: str
    alert_types: list[str] = Field(default_factory=list)
    allowed_tools: list[str]
    default_metrics: list[str] = Field(default_factory=list)
    log_keywords: list[str] = Field(default_factory=list)
    trace_policy: TracePolicy = TracePolicy.CONDITIONAL
    confidence_penalty: float = Field(default=0.0, ge=0.0, le=1.0)
    requires_human_confirmation: bool = True

    @field_validator("trace_policy", mode="before")
    @classmethod
    def normalize_trace_policy(cls, value: object) -> object:
        if isinstance(value, str):
            return value.upper()
        return value

    @field_validator("strategy_id", mode="before")
    @classmethod
    def strategy_id_not_blank(cls, value: object) -> str:
        if not isinstance(value, str):
            msg = "strategy_id must be a string"
            raise TypeError(msg)
        stripped = value.strip()
        if not stripped:
            msg = "strategy_id must not be blank"
            raise ValueError(msg)
        return stripped

    @field_validator("allowed_tools")
    @classmethod
    def allowed_tools_not_empty(cls, value: list[str]) -> list[str]:
        if not value:
            msg = "allowed_tools must not be empty"
            raise ValueError(msg)
        seen: set[str] = set()
        deduped: list[str] = []
        for item in value:
            stripped = item.strip()
            if not stripped:
                msg = "allowed_tools entries must not be blank"
                raise ValueError(msg)
            if stripped not in seen:
                seen.add(stripped)
                deduped.append(stripped)
        return deduped


class InvestigationPlan(BaseModel):
    """Supervisor-produced plan for the first round of tool execution.

    ``rationale`` is a brief decision summary only — not a full chain-of-thought log.
    """

    round_one_tools: list[ToolCall]
    rationale: str
    keywords: list[str] = Field(default_factory=list)
    metrics: list[str] = Field(default_factory=list)

    @field_validator("rationale", mode="before")
    @classmethod
    def rationale_not_blank(cls, value: object) -> str:
        if not isinstance(value, str):
            msg = "rationale must be a string"
            raise TypeError(msg)
        stripped = value.strip()
        if not stripped:
            msg = "rationale must not be blank"
            raise ValueError(msg)
        return stripped

    @model_validator(mode="after")
    def round_one_tools_not_supplementary(self) -> Self:
        for tool in self.round_one_tools:
            if tool.round != ToolRound.FIRST:
                msg = "round_one_tools must only contain FIRST round tool calls"
                raise ValueError(msg)
        return self
