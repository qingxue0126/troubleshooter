"""Read-only tool abstractions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from app.core.exceptions import SecurityViolationError

FORBIDDEN_TOOL_KEYWORDS: frozenset[str] = frozenset(
    {
        "delete",
        "update",
        "insert",
        "shutdown",
        "restart",
        "write",
        "rollback",
        "deploy",
    }
)


@dataclass(frozen=True)
class ToolOutput:
    """Successful tool output before ToolResult wrapping."""

    message: str
    data: dict[str, Any] | list[Any] | None = None
    evidence_ids: list[str] = field(default_factory=list)


class ReadOnlyTool(ABC):
    """Base class for read-only investigation tools."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Stable tool identifier used in strategies and executor registration."""

    @property
    @abstractmethod
    def description(self) -> str:
        """Human-readable tool description for agent prompts."""

    @property
    @abstractmethod
    def parameter_model(self) -> type[BaseModel]:
        """Pydantic model describing and validating tool input parameters."""

    @property
    def timeout_seconds(self) -> float | None:
        """Optional per-tool timeout override; executor policy applies when None."""
        return None

    def validate_readonly(self) -> None:
        """Ensure the tool name does not imply write capabilities."""
        lower_name = self.name.lower()
        for keyword in FORBIDDEN_TOOL_KEYWORDS:
            if keyword in lower_name:
                msg = f"Tool name '{self.name}' contains forbidden keyword '{keyword}'"
                raise SecurityViolationError(msg)

    def validate_parameters(self, parameters: dict[str, Any]) -> BaseModel:
        """Validate raw parameters against the tool schema."""
        return self.parameter_model.model_validate(parameters)

    @abstractmethod
    def execute(self, parameters: BaseModel) -> ToolOutput:
        """Execute the read-only tool with validated parameters."""
