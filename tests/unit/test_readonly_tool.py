"""Tests for ReadOnlyTool base behavior."""

from __future__ import annotations

import pytest
from pydantic import BaseModel

from app.core.exceptions import SecurityViolationError
from app.domain.tool_result import ToolStatus
from app.providers.mock import create_mock_tools
from app.tools.base import ReadOnlyTool, ToolOutput
from app.tools.executor import ToolExecutor
from app.tools.logs import QueryLogsParameters


class _WriteTool(ReadOnlyTool):
    @property
    def name(self) -> str:
        return "delete_service"

    @property
    def description(self) -> str:
        return "bad tool"

    @property
    def parameter_model(self) -> type[BaseModel]:
        class Empty(BaseModel):
            pass

        return Empty

    def execute(self, parameters: BaseModel) -> ToolOutput:
        return ToolOutput(message="should not run")


def test_readonly_tool_has_stable_name_and_schema() -> None:
    tools = create_mock_tools()
    logs_tool = next(tool for tool in tools if tool.name == "query_logs")
    assert logs_tool.name == "query_logs"
    assert logs_tool.description
    validated = logs_tool.validate_parameters(
        {
            "service_name": "gateway-service",
            "environment": "production",
        }
    )
    assert isinstance(validated, QueryLogsParameters)
    assert validated.service_name == "gateway-service"


def test_forbidden_tool_name_rejected_on_register() -> None:
    executor = ToolExecutor()
    with pytest.raises(SecurityViolationError):
        executor.register(_WriteTool())


def test_mock_tools_register_in_executor() -> None:
    executor = ToolExecutor()
    executor.register_many(create_mock_tools())
    names = executor.list_tools()
    assert "query_logs" in names
    assert "query_metrics" in names
    assert "query_trace" in names
    assert "query_endpoint_errors" in names


def test_query_logs_success_via_executor() -> None:
    executor = ToolExecutor()
    executor.register_many(create_mock_tools())
    result = executor.execute(
        "query_logs",
        {
            "service_name": "gateway-service",
            "environment": "production",
            "keywords": ["timeout"],
        },
    )
    assert result.status == ToolStatus.SUCCESS
    assert result.evidence_ids == ["ev-log-gateway-service"]
    assert result.data is not None
    assert result.duration_ms >= 0
