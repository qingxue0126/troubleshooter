"""Trace provider protocol."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class TraceSpan:
    """A span in a distributed trace."""

    name: str
    duration_ms: float
    percentage: float
    status: str = "OK"


@dataclass(frozen=True)
class TraceQueryResult:
    """Structured trace query response."""

    trace_id: str
    service_name: str
    total_duration_ms: float
    spans: list[TraceSpan] = field(default_factory=list)
    evidence_id: str = ""


class TraceProvider(Protocol):
    """Read-only trace data source."""

    def query_trace(self, trace_id: str) -> TraceQueryResult:
        """Return trace details for a trace identifier."""
