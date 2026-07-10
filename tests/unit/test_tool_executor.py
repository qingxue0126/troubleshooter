"""Tests for ToolExecutor."""

from __future__ import annotations

import time

import pytest
from pydantic import BaseModel

from app.core.exceptions import SecurityViolationError
from app.core.execution_policy import ExecutionPolicy
from app.domain.tool_result import ToolStatus
from app.providers.mock import create_mock_tools
from app.tools.base import ReadOnlyTool, ToolOutput
from app.tools.executor import ToolExecutor


class SlowToolParameters(BaseModel):
    delay_seconds: float = 0.1


class SlowTool(ReadOnlyTool):
    def __init__(self, name: str = "slow_tool", delay: float = 0.1) -> None:
        self._name = name
        self._delay = delay

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return "Slow tool for timeout and parallel tests"

    @property
    def parameter_model(self) -> type[BaseModel]:
        return SlowToolParameters

    @property
    def timeout_seconds(self) -> float | None:
        return None

    def execute(self, parameters: BaseModel) -> ToolOutput:
        params = SlowToolParameters.model_validate(parameters)
        time.sleep(params.delay_seconds)
        return ToolOutput(message="slow done", data={"ok": True})


class ExplodingTool(ReadOnlyTool):
    @property
    def name(self) -> str:
        return "exploding_tool"

    @property
    def description(self) -> str:
        return "Always fails"

    @property
    def parameter_model(self) -> type[BaseModel]:
        class Empty(BaseModel):
            pass

        return Empty

    def execute(self, parameters: BaseModel) -> ToolOutput:
        msg = "boom"
        raise RuntimeError(msg)


def _build_executor(**policy_overrides: float | int) -> ToolExecutor:
    policy = ExecutionPolicy(
        max_parallel_tools=4,
        per_tool_timeout_seconds=float(policy_overrides.get("per_tool_timeout_seconds", 5.0)),
        total_investigation_timeout_seconds=float(
            policy_overrides.get("total_investigation_timeout_seconds", 30.0)
        ),
        max_trace_queries=5,
    )
    executor = ToolExecutor(policy=policy)
    executor.register_many(create_mock_tools())
    return executor


def test_tool_executor_single_success() -> None:
    executor = _build_executor()
    result = executor.execute(
        "query_metrics",
        {
            "service_name": "gateway-service",
            "environment": "production",
            "metrics": ["service_latency"],
        },
    )
    assert result.status == ToolStatus.SUCCESS
    assert result.tool_name == "query_metrics"


def test_tool_executor_tool_not_found() -> None:
    executor = _build_executor()
    result = executor.execute("missing_tool", {})
    assert result.status == ToolStatus.FAILED
    assert "not found" in result.message


def test_tool_executor_parameter_validation_failure() -> None:
    executor = _build_executor()
    result = executor.execute("query_logs", {"service_name": "", "environment": "prod"})
    assert result.status == ToolStatus.FAILED
    assert "Invalid parameters" in result.message


def test_tool_executor_tool_exception() -> None:
    executor = _build_executor()
    executor.register(ExplodingTool())
    result = executor.execute("exploding_tool", {})
    assert result.status == ToolStatus.FAILED
    assert "boom" in result.message


def test_tool_executor_tool_timeout() -> None:
    policy = ExecutionPolicy(
        max_parallel_tools=2,
        per_tool_timeout_seconds=0.2,
        total_investigation_timeout_seconds=5.0,
        max_trace_queries=5,
    )
    executor = ToolExecutor(policy=policy)
    executor.register(SlowTool(delay=1.0))
    result = executor.execute("slow_tool", {"delay_seconds": 1.0})
    assert result.status == ToolStatus.TIMEOUT
    assert "超时" in result.message


def test_tool_executor_whitelist_rejection() -> None:
    executor = _build_executor()
    result = executor.execute(
        "query_logs",
        {"service_name": "gateway-service", "environment": "production"},
        allowed_tools=["query_metrics"],
    )
    assert result.status == ToolStatus.FAILED
    assert "whitelist" in result.message


def test_tool_executor_parallel_success() -> None:
    executor = _build_executor()
    results = executor.execute_parallel(
        [
            (
                "query_logs",
                {"service_name": "gateway-service", "environment": "production"},
            ),
            (
                "query_metrics",
                {
                    "service_name": "gateway-service",
                    "environment": "production",
                    "metrics": ["service_qps"],
                },
            ),
        ]
    )
    assert len(results) == 2
    assert all(result.status == ToolStatus.SUCCESS for result in results)


def test_parallel_faster_than_serial() -> None:
    policy = ExecutionPolicy(
        max_parallel_tools=2,
        per_tool_timeout_seconds=5.0,
        total_investigation_timeout_seconds=10.0,
        max_trace_queries=5,
    )
    executor = ToolExecutor(policy=policy)
    executor.register(SlowTool(name="slow_a", delay=0.4))
    executor.register(SlowTool(name="slow_b", delay=0.4))

    serial_start = time.monotonic()
    executor.execute("slow_a", {"delay_seconds": 0.4})
    executor.execute("slow_b", {"delay_seconds": 0.4})
    serial_elapsed = time.monotonic() - serial_start

    parallel_start = time.monotonic()
    executor.execute_parallel(
        [
            ("slow_a", {"delay_seconds": 0.4}),
            ("slow_b", {"delay_seconds": 0.4}),
        ]
    )
    parallel_elapsed = time.monotonic() - parallel_start

    assert serial_elapsed >= 0.7
    assert parallel_elapsed < serial_elapsed


def test_tool_whitelist_security_policy_direct() -> None:
    from app.core.security import SecurityPolicy

    policy = SecurityPolicy()
    with pytest.raises(SecurityViolationError):
        policy.validate_tool_allowed("query_trace", ["query_logs"])
