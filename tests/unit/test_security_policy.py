"""Tests for SecurityPolicy beyond redaction."""

from __future__ import annotations

import pytest

from app.core.exceptions import SecurityViolationError
from app.core.execution_policy import ExecutionPolicy
from app.core.security import SecurityPolicy


def test_endpoint_root_rejected() -> None:
    policy = SecurityPolicy()
    with pytest.raises(SecurityViolationError, match="/"):
        policy.validate_endpoint_for_errors_query("/")


def test_endpoint_empty_rejected() -> None:
    policy = SecurityPolicy()
    with pytest.raises(SecurityViolationError):
        policy.validate_endpoint_for_errors_query("   ")


def test_trace_limit_enforced() -> None:
    policy = SecurityPolicy(ExecutionPolicy(max_trace_queries=3))
    with pytest.raises(SecurityViolationError):
        policy.validate_trace_limit(4)


def test_tool_whitelist_enforced() -> None:
    policy = SecurityPolicy()
    with pytest.raises(SecurityViolationError):
        policy.validate_tool_allowed("query_trace", ["query_logs", "query_metrics"])
