"""Query metrics read-only tool."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from app.core.exceptions import ProviderError
from app.providers.metric_provider import MetricProvider
from app.tools.base import ReadOnlyTool, ToolOutput


class QueryMetricsParameters(BaseModel):
    """Input schema for query_metrics."""

    service_name: str
    environment: str
    metrics: list[str] = Field(default_factory=list)

    @field_validator("service_name", "environment", mode="before")
    @classmethod
    def require_non_blank(cls, value: object) -> str:
        if not isinstance(value, str):
            msg = "Expected string"
            raise TypeError(msg)
        stripped = value.strip()
        if not stripped:
            msg = "Field must not be blank"
            raise ValueError(msg)
        return stripped


class QueryMetricsTool(ReadOnlyTool):
    """Read-only tool for querying service metrics."""

    def __init__(self, provider: MetricProvider) -> None:
        self._provider = provider

    @property
    def name(self) -> str:
        return "query_metrics"

    @property
    def description(self) -> str:
        return "Query monitoring metrics such as QPS, latency, and error rate."

    @property
    def parameter_model(self) -> type[BaseModel]:
        return QueryMetricsParameters

    def execute(self, parameters: BaseModel) -> ToolOutput:
        params = QueryMetricsParameters.model_validate(parameters)
        try:
            result = self._provider.query_metrics(
                service_name=params.service_name,
                environment=params.environment,
                metric_names=params.metrics,
            )
        except ProviderError as exc:
            msg = f"Metric query failed: {exc}"
            raise ProviderError(msg) from exc

        metrics = [
            {
                "name": point.name,
                "value": point.value,
                "unit": point.unit,
                "time_range": point.time_range,
            }
            for point in result.metrics
        ]
        evidence_ids = [result.evidence_id] if result.evidence_id else []
        return ToolOutput(
            message=f"Retrieved {len(metrics)} metrics",
            data={"metrics": metrics},
            evidence_ids=evidence_ids,
        )
