"""Log provider protocol."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class LogEntry:
    """A single log entry from a provider."""

    timestamp: datetime
    level: str
    message: str
    trace_id: str | None = None
    endpoint: str | None = None


@dataclass(frozen=True)
class LogQueryResult:
    """Structured log query response."""

    service_name: str
    environment: str
    entries: list[LogEntry] = field(default_factory=list)
    evidence_id: str = ""


class LogProvider(Protocol):
    """Read-only log data source."""

    def query_logs(
        self,
        service_name: str,
        environment: str,
        keywords: list[str],
        minutes: int,
    ) -> LogQueryResult:
        """Return log entries matching the query."""

    def query_endpoint_errors(
        self,
        service_name: str,
        endpoint: str,
        limit: int,
    ) -> LogQueryResult:
        """Return error logs for a specific endpoint."""
