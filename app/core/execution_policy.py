"""Execution policy for tool concurrency, timeouts, and retry limits."""

from __future__ import annotations

from typing import Self

from pydantic import BaseModel, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ExecutionPolicy(BaseModel):
    """Unified execution constraints for tool calls and validation retries."""

    max_parallel_tools: int = Field(default=4, ge=1)
    per_tool_timeout_seconds: float = Field(default=5.0, gt=0)
    total_investigation_timeout_seconds: float = Field(default=30.0, gt=0)
    max_trace_queries: int = Field(default=5, ge=0)
    max_format_retries: int = Field(default=1, ge=0)
    max_content_retries: int = Field(default=2, ge=0)

    @model_validator(mode="after")
    def total_timeout_not_less_than_per_tool(self) -> Self:
        if self.total_investigation_timeout_seconds < self.per_tool_timeout_seconds:
            msg = "total_investigation_timeout_seconds must be >= per_tool_timeout_seconds"
            raise ValueError(msg)
        return self


class ExecutionPolicySettings(BaseSettings):
    """Load execution policy fields from TROUBLESHOOTER_* environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="TROUBLESHOOTER_",
        extra="ignore",
    )

    max_parallel_tools: int = 4
    per_tool_timeout_seconds: float = 5.0
    total_investigation_timeout_seconds: float = 30.0
    max_trace_queries: int = 5
    max_format_retries: int = 1
    max_content_retries: int = 2

    def to_policy(self) -> ExecutionPolicy:
        """Convert settings to a validated ExecutionPolicy model."""
        return ExecutionPolicy(
            max_parallel_tools=self.max_parallel_tools,
            per_tool_timeout_seconds=self.per_tool_timeout_seconds,
            total_investigation_timeout_seconds=self.total_investigation_timeout_seconds,
            max_trace_queries=self.max_trace_queries,
            max_format_retries=self.max_format_retries,
            max_content_retries=self.max_content_retries,
        )


def load_execution_policy() -> ExecutionPolicy:
    """Load execution policy from environment with defaults."""
    return ExecutionPolicySettings().to_policy()
