"""Tests for ExecutionPolicy."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.execution_policy import (
    ExecutionPolicy,
    ExecutionPolicySettings,
    load_execution_policy,
)


def test_execution_policy_defaults() -> None:
    policy = ExecutionPolicy()
    assert policy.max_parallel_tools == 4
    assert policy.max_format_retries == 1
    assert policy.max_content_retries == 2


def test_execution_policy_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TROUBLESHOOTER_MAX_PARALLEL_TOOLS", "8")
    monkeypatch.setenv("TROUBLESHOOTER_PER_TOOL_TIMEOUT_SECONDS", "10")
    settings = ExecutionPolicySettings()
    policy = settings.to_policy()
    assert policy.max_parallel_tools == 8
    assert policy.per_tool_timeout_seconds == 10.0


def test_total_timeout_not_less_than_tool_timeout() -> None:
    with pytest.raises(ValidationError):
        ExecutionPolicy(
            per_tool_timeout_seconds=10.0,
            total_investigation_timeout_seconds=5.0,
        )


def test_parallel_tools_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        ExecutionPolicy(max_parallel_tools=0)


def test_load_execution_policy_returns_valid_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TROUBLESHOOTER_MAX_PARALLEL_TOOLS", raising=False)
    policy = load_execution_policy()
    assert isinstance(policy, ExecutionPolicy)
