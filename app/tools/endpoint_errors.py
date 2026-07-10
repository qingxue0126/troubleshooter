"""Query endpoint errors read-only tool."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.core.exceptions import ProviderError
from app.core.security import SecurityPolicy
from app.providers.log_provider import LogProvider
from app.tools.base import ReadOnlyTool, ToolOutput


class QueryEndpointErrorsParameters(BaseModel):
    """Input schema for query_endpoint_errors."""

    service_name: str
    endpoint: str
    max_traces: int = Field(default=5, ge=1, le=20)

    @field_validator("service_name", mode="before")
    @classmethod
    def service_name_not_blank(cls, value: object) -> str:
        if not isinstance(value, str):
            msg = "Expected string"
            raise TypeError(msg)
        stripped = value.strip()
        if not stripped:
            msg = "service_name must not be blank"
            raise ValueError(msg)
        return stripped

    @field_validator("endpoint", mode="before")
    @classmethod
    def endpoint_not_blank(cls, value: object) -> str:
        if not isinstance(value, str):
            msg = "Expected string"
            raise TypeError(msg)
        stripped = value.strip()
        if not stripped:
            msg = "endpoint must not be blank"
            raise ValueError(msg)
        return stripped


class QueryEndpointErrorsTool(ReadOnlyTool):
    """Read-only tool for querying endpoint error logs and extracting trace IDs."""

    def __init__(
        self,
        provider: LogProvider,
        security_policy: SecurityPolicy | None = None,
    ) -> None:
        self._provider = provider
        self._security = security_policy or SecurityPolicy()

    @property
    def name(self) -> str:
        return "query_endpoint_errors"

    @property
    def description(self) -> str:
        return "Query error logs for an endpoint and extract trace IDs."

    @property
    def parameter_model(self) -> type[BaseModel]:
        return QueryEndpointErrorsParameters

    def execute(self, parameters: BaseModel) -> ToolOutput:
        params = QueryEndpointErrorsParameters.model_validate(parameters)
        self._security.validate_endpoint_for_errors_query(params.endpoint)
        self._security.validate_trace_limit(params.max_traces)

        try:
            result = self._provider.query_endpoint_errors(
                service_name=params.service_name,
                endpoint=params.endpoint,
                limit=params.max_traces,
            )
        except ProviderError as exc:
            msg = f"Endpoint error query failed: {exc}"
            raise ProviderError(msg) from exc

        trace_ids: list[str] = []
        seen: set[str] = set()
        for entry in result.entries:
            if entry.trace_id and entry.trace_id not in seen:
                seen.add(entry.trace_id)
                trace_ids.append(entry.trace_id)
            if len(trace_ids) >= params.max_traces:
                break

        evidence_ids = [result.evidence_id] if result.evidence_id else []
        return ToolOutput(
            message=f"Found {len(result.entries)} errors, trace_ids={len(trace_ids)}",
            data={
                "endpoint": params.endpoint,
                "error_count": len(result.entries),
                "trace_ids": trace_ids,
            },
            evidence_ids=evidence_ids,
        )

    def validate_parameters(self, parameters: dict[str, Any]) -> BaseModel:
        validated = super().validate_parameters(parameters)
        endpoint = getattr(validated, "endpoint", None)
        if isinstance(endpoint, str):
            self._security.validate_endpoint_for_errors_query(endpoint)
        max_traces = getattr(validated, "max_traces", None)
        if isinstance(max_traces, int):
            self._security.validate_trace_limit(max_traces)
        return validated
