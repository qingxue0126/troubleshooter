"""Query trace read-only tool."""

from __future__ import annotations

from pydantic import BaseModel, field_validator

from app.core.exceptions import ProviderError
from app.providers.trace_provider import TraceProvider
from app.tools.base import ReadOnlyTool, ToolOutput


class QueryTraceParameters(BaseModel):
    """Input schema for query_trace."""

    trace_id: str

    @field_validator("trace_id", mode="before")
    @classmethod
    def require_non_blank(cls, value: object) -> str:
        if not isinstance(value, str):
            msg = "Expected string"
            raise TypeError(msg)
        stripped = value.strip()
        if not stripped:
            msg = "trace_id must not be blank"
            raise ValueError(msg)
        return stripped


class QueryTraceTool(ReadOnlyTool):
    """Read-only tool for querying distributed traces."""

    def __init__(self, provider: TraceProvider) -> None:
        self._provider = provider

    @property
    def name(self) -> str:
        return "query_trace"

    @property
    def description(self) -> str:
        return "Query distributed trace details by trace_id."

    @property
    def parameter_model(self) -> type[BaseModel]:
        return QueryTraceParameters

    def execute(self, parameters: BaseModel) -> ToolOutput:
        params = QueryTraceParameters.model_validate(parameters)
        try:
            result = self._provider.query_trace(params.trace_id)
        except ProviderError:
            raise

        spans = [
            {
                "name": span.name,
                "duration_ms": span.duration_ms,
                "percentage": span.percentage,
                "status": span.status,
            }
            for span in result.spans
        ]
        evidence_ids = [result.evidence_id] if result.evidence_id else []
        return ToolOutput(
            message=f"Trace {result.trace_id} spans={len(spans)}",
            data={
                "trace_id": result.trace_id,
                "service_name": result.service_name,
                "total_duration_ms": result.total_duration_ms,
                "spans": spans,
            },
            evidence_ids=evidence_ids,
        )
