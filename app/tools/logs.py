"""Query logs read-only tool."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from app.core.exceptions import ProviderError
from app.providers.log_provider import LogProvider
from app.tools.base import ReadOnlyTool, ToolOutput


class QueryLogsParameters(BaseModel):
    """Input schema for query_logs."""

    service_name: str
    environment: str
    keywords: list[str] = Field(default_factory=list)
    minutes: int = Field(default=30, ge=1, le=1440)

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


class QueryLogsTool(ReadOnlyTool):
    """Read-only tool for querying application logs."""

    def __init__(self, provider: LogProvider) -> None:
        self._provider = provider

    @property
    def name(self) -> str:
        return "query_logs"

    @property
    def description(self) -> str:
        return "Query and summarize application logs for a service."

    @property
    def parameter_model(self) -> type[BaseModel]:
        return QueryLogsParameters

    def execute(self, parameters: BaseModel) -> ToolOutput:
        params = QueryLogsParameters.model_validate(parameters)
        try:
            result = self._provider.query_logs(
                service_name=params.service_name,
                environment=params.environment,
                keywords=params.keywords,
                minutes=params.minutes,
            )
        except ProviderError as exc:
            msg = f"Log query failed: {exc}"
            raise ProviderError(msg) from exc

        entries = [
            {
                "timestamp": entry.timestamp.isoformat(),
                "level": entry.level,
                "message": entry.message,
                "trace_id": entry.trace_id,
                "endpoint": entry.endpoint,
            }
            for entry in result.entries
        ]
        evidence_ids = [result.evidence_id] if result.evidence_id else []
        return ToolOutput(
            message=f"Found {len(entries)} log entries",
            data={"entries": entries, "count": len(entries)},
            evidence_ids=evidence_ids,
        )
