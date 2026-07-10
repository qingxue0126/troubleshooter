"""Metric provider protocol."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class MetricPoint:
    """A single metric observation."""

    name: str
    value: float | int
    unit: str
    time_range: str


@dataclass(frozen=True)
class MetricQueryResult:
    """Structured metric query response."""

    service_name: str
    environment: str
    metrics: list[MetricPoint] = field(default_factory=list)
    evidence_id: str = ""


class MetricProvider(Protocol):
    """Read-only metric data source."""

    def query_metrics(
        self,
        service_name: str,
        environment: str,
        metric_names: list[str],
    ) -> MetricQueryResult:
        """Return requested metrics for a service."""
