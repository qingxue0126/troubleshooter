"""Tests for mock providers and query tools."""

from __future__ import annotations

import pytest

from app.core.exceptions import ProviderError, SecurityViolationError
from app.core.execution_policy import ExecutionPolicy
from app.core.security import SecurityPolicy
from app.domain.tool_result import ToolStatus
from app.providers.mock import create_mock_providers, create_mock_tools
from app.providers.mock.trace_provider import MockTraceProvider
from app.tools.endpoint_errors import QueryEndpointErrorsTool
from app.tools.executor import ToolExecutor


def test_mock_log_provider_returns_stable_data() -> None:
    providers = create_mock_providers()
    result = providers.logs.query_logs("gateway-service", "production", ["timeout"], 30)
    assert len(result.entries) == 1
    assert result.evidence_id == "ev-log-gateway-service"


def test_mock_trace_provider_not_found() -> None:
    provider = MockTraceProvider()
    with pytest.raises(ProviderError):
        provider.query_trace("missing-trace")


def test_endpoint_errors_rejects_root_path() -> None:
    providers = create_mock_providers()
    tool = QueryEndpointErrorsTool(providers.logs)
    with pytest.raises(SecurityViolationError):
        tool.validate_parameters(
            {"service_name": "gateway-service", "endpoint": "/"},
        )


def test_endpoint_errors_extracts_deduplicated_trace_ids() -> None:
    executor = ToolExecutor()
    executor.register_many(create_mock_tools())
    result = executor.execute(
        "query_endpoint_errors",
        {
            "service_name": "gateway-service",
            "endpoint": "/api/opinion/list",
        },
    )
    assert result.status == ToolStatus.SUCCESS
    assert result.data is not None
    assert result.data["trace_ids"] == ["trace-gateway-001"]


def test_endpoint_errors_rejects_excessive_trace_limit() -> None:
    policy = ExecutionPolicy(max_trace_queries=2)
    providers = create_mock_providers()
    tool = QueryEndpointErrorsTool(providers.logs, SecurityPolicy(policy))
    with pytest.raises(SecurityViolationError):
        tool.validate_parameters(
            {
                "service_name": "gateway-service",
                "endpoint": "/api/opinion/list",
                "max_traces": 5,
            }
        )


def test_query_trace_success() -> None:
    executor = ToolExecutor()
    executor.register_many(create_mock_tools())
    result = executor.execute("query_trace", {"trace_id": "trace-gateway-001"})
    assert result.status == ToolStatus.SUCCESS
    assert result.data is not None
    assert result.data["total_duration_ms"] == 30200.0
