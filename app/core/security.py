"""Sensitive data redaction and security policy."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.core.exceptions import SecurityViolationError
from app.core.execution_policy import ExecutionPolicy, load_execution_policy

REDACTED_PLACEHOLDER = "***REDACTED***"

_PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)")
_EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
)
_BEARER_PATTERN = re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
_SENSITIVE_KEY_PATTERN = re.compile(
    r"(authorization|cookie|access_token|refresh_token|api_key|password|secret|token)",
    re.IGNORECASE,
)


def redact_sensitive_text(text: str) -> str:
    """Redact known sensitive patterns from plain text."""
    redacted = _BEARER_PATTERN.sub(f"Bearer {REDACTED_PLACEHOLDER}", text)
    redacted = _EMAIL_PATTERN.sub(REDACTED_PLACEHOLDER, redacted)
    redacted = _PHONE_PATTERN.sub(REDACTED_PLACEHOLDER, redacted)
    return redacted


def _redact_value(key: str | None, value: Any) -> Any:
    if isinstance(value, Mapping):
        return redact_mapping(value)
    if isinstance(value, list):
        return [_redact_value(None, item) for item in value]
    if key is not None and _SENSITIVE_KEY_PATTERN.search(key):
        return REDACTED_PLACEHOLDER
    if isinstance(value, str):
        return redact_sensitive_text(value)
    return value


def redact_mapping(data: Mapping[str, Any]) -> dict[str, Any]:
    """Return a redacted copy of a mapping without mutating the input."""
    result: dict[str, Any] = {}
    for key, value in data.items():
        result[key] = _redact_value(key, value)
    return result


class SecurityPolicy:
    """Validates tool whitelist membership and dangerous query parameters."""

    def __init__(self, policy: ExecutionPolicy | None = None) -> None:
        self._policy = policy or load_execution_policy()

    @property
    def execution_policy(self) -> ExecutionPolicy:
        return self._policy

    def validate_tool_allowed(self, tool_name: str, allowed_tools: list[str]) -> None:
        """Ensure the tool is present in the strategy whitelist."""
        if tool_name not in allowed_tools:
            msg = f"Tool '{tool_name}' is not in the allowed tools whitelist"
            raise SecurityViolationError(msg)

    def validate_endpoint_for_errors_query(self, endpoint: str | None) -> None:
        """Reject empty or root-path endpoint queries."""
        if endpoint is None or not endpoint.strip():
            msg = "endpoint is required for endpoint error queries"
            raise SecurityViolationError(msg)
        normalized = endpoint.strip()
        if normalized == "/":
            msg = "endpoint '/' is too broad for endpoint error queries"
            raise SecurityViolationError(msg)

    def validate_trace_limit(self, count: int) -> None:
        """Ensure trace analysis count does not exceed policy limits."""
        if count > self._policy.max_trace_queries:
            msg = (
                f"Requested trace count {count} exceeds max_trace_queries="
                f"{self._policy.max_trace_queries}"
            )
            raise SecurityViolationError(msg)
