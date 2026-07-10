"""Tool execution engine with timeout isolation and parallel support."""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FuturesTimeoutError
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ValidationError

from app.core.exceptions import ProviderError, SecurityViolationError, ToolExecutionError
from app.core.execution_policy import ExecutionPolicy, load_execution_policy
from app.core.security import SecurityPolicy
from app.domain.tool_result import ToolResult, ToolStatus
from app.tools.base import ReadOnlyTool, ToolOutput


class ToolExecutor:
    """Executes read-only tools with concurrency limits and timeout isolation."""

    def __init__(
        self,
        policy: ExecutionPolicy | None = None,
        security_policy: SecurityPolicy | None = None,
    ) -> None:
        self._policy = policy or load_execution_policy()
        self._security = security_policy or SecurityPolicy(self._policy)
        self._tools: dict[str, ReadOnlyTool] = {}
        self._executor = ThreadPoolExecutor(max_workers=self._policy.max_parallel_tools)

    @property
    def policy(self) -> ExecutionPolicy:
        return self._policy

    def register(self, tool: ReadOnlyTool) -> None:
        """Register a read-only tool by its stable name."""
        tool.validate_readonly()
        self._tools[tool.name] = tool

    def register_many(self, tools: list[ReadOnlyTool]) -> None:
        """Register multiple tools."""
        for tool in tools:
            self.register(tool)

    def get_tool(self, name: str) -> ReadOnlyTool | None:
        """Look up a registered tool by name."""
        return self._tools.get(name)

    def list_tools(self) -> list[str]:
        """Return registered tool names."""
        return sorted(self._tools.keys())

    def execute(
        self,
        tool_name: str,
        parameters: dict[str, Any],
        allowed_tools: list[str] | None = None,
    ) -> ToolResult:
        """Execute a single tool with per-tool timeout isolation."""
        started_at = datetime.now(tz=UTC)
        timeout = self._per_tool_timeout(tool_name)
        future = self._executor.submit(
            self._run_tool_sync,
            tool_name,
            parameters,
            allowed_tools,
        )
        try:
            output, finished_at = future.result(timeout=timeout)
        except FuturesTimeoutError:
            future.cancel()
            finished_at = datetime.now(tz=UTC)
            message = f"{tool_name} 超时，继续基于日志、Trace 和历史案例进行排查"  # noqa: RUF001
            return self._build_result(
                tool_name=tool_name,
                status=ToolStatus.TIMEOUT,
                message=message,
                started_at=started_at,
                finished_at=finished_at,
            )
        except Exception as exc:
            finished_at = datetime.now(tz=UTC)
            return self._build_result(
                tool_name=tool_name,
                status=ToolStatus.FAILED,
                message=str(exc),
                started_at=started_at,
                finished_at=finished_at,
            )

        return self._build_result(
            tool_name=tool_name,
            status=ToolStatus.SUCCESS,
            message=output.message,
            started_at=started_at,
            finished_at=finished_at,
            data=output.data,
            evidence_ids=output.evidence_ids,
        )

    def execute_parallel(
        self,
        calls: list[tuple[str, dict[str, Any]]],
        allowed_tools: list[str] | None = None,
    ) -> list[ToolResult]:
        """Execute multiple tools concurrently within total investigation timeout."""
        if not calls:
            return []

        futures: dict[Future[tuple[ToolOutput, datetime]], tuple[int, str, datetime]] = {}
        for index, (tool_name, parameters) in enumerate(calls):
            started_at = datetime.now(tz=UTC)
            future = self._executor.submit(
                self._run_tool_sync,
                tool_name,
                parameters,
                allowed_tools,
            )
            futures[future] = (index, tool_name, started_at)

        results: list[ToolResult | None] = [None] * len(calls)
        total_timeout = self._policy.total_investigation_timeout_seconds

        try:
            for future in as_completed(futures, timeout=total_timeout):
                index, tool_name, started_at = futures[future]
                try:
                    output, finished_at = future.result()
                    results[index] = self._build_result(
                        tool_name=tool_name,
                        status=ToolStatus.SUCCESS,
                        message=output.message,
                        started_at=started_at,
                        finished_at=finished_at,
                        data=output.data,
                        evidence_ids=output.evidence_ids,
                    )
                except Exception as exc:
                    finished_at = datetime.now(tz=UTC)
                    results[index] = self._build_result(
                        tool_name=tool_name,
                        status=ToolStatus.FAILED,
                        message=str(exc),
                        started_at=started_at,
                        finished_at=finished_at,
                    )
        except FuturesTimeoutError:
            for future, (index, tool_name, started_at) in futures.items():
                if results[index] is not None:
                    continue
                if not future.done():
                    future.cancel()
                finished_at = datetime.now(tz=UTC)
                results[index] = self._build_result(
                    tool_name=tool_name,
                    status=ToolStatus.TIMEOUT,
                    message=(
                        f"{tool_name} 超时，继续基于日志、Trace 和历史案例进行排查"  # noqa: RUF001
                    ),
                    started_at=started_at,
                    finished_at=finished_at,
                )

        return [result for result in results if result is not None]

    def shutdown(self, wait: bool = True) -> None:
        """Shut down the underlying thread pool."""
        self._executor.shutdown(wait=wait)

    def _per_tool_timeout(self, tool_name: str) -> float:
        tool = self._tools.get(tool_name)
        if tool is not None and tool.timeout_seconds is not None:
            return tool.timeout_seconds
        return self._policy.per_tool_timeout_seconds

    def _run_tool_sync(
        self,
        tool_name: str,
        parameters: dict[str, Any],
        allowed_tools: list[str] | None,
    ) -> tuple[ToolOutput, datetime]:
        tool = self._tools.get(tool_name)
        if tool is None:
            msg = f"Tool not found: {tool_name}"
            raise ToolExecutionError(msg)

        if allowed_tools is not None:
            self._security.validate_tool_allowed(tool_name, allowed_tools)

        try:
            validated = tool.validate_parameters(parameters)
        except ValidationError as exc:
            msg = f"Invalid parameters for {tool_name}: {exc}"
            raise ToolExecutionError(msg) from exc

        if isinstance(validated, BaseModel):
            self._apply_tool_security(tool_name, validated)

        try:
            output = tool.execute(validated)
        except SecurityViolationError:
            raise
        except ProviderError:
            raise
        except Exception as exc:
            msg = f"Tool {tool_name} failed: {exc}"
            raise ToolExecutionError(msg) from exc

        return output, datetime.now(tz=UTC)

    def _apply_tool_security(self, tool_name: str, validated: BaseModel) -> None:
        if tool_name == "query_endpoint_errors":
            endpoint = getattr(validated, "endpoint", None)
            self._security.validate_endpoint_for_errors_query(
                endpoint if isinstance(endpoint, str) else None
            )
            max_traces = getattr(validated, "max_traces", None)
            if isinstance(max_traces, int):
                self._security.validate_trace_limit(max_traces)

    def _build_result(
        self,
        tool_name: str,
        status: ToolStatus,
        message: str,
        started_at: datetime,
        finished_at: datetime,
        data: dict[str, Any] | list[Any] | None = None,
        evidence_ids: list[str] | None = None,
    ) -> ToolResult:
        duration_ms = max(int((finished_at - started_at).total_seconds() * 1000), 0)
        return ToolResult(
            tool_name=tool_name,
            status=status,
            message=message,
            data=data,
            started_at=started_at,
            finished_at=finished_at,
            duration_ms=duration_ms,
            evidence_ids=evidence_ids or [],
        )
