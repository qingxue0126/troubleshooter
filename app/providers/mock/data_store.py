"""Unified in-memory mock data store for providers."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.providers.log_provider import LogEntry
from app.providers.metric_provider import MetricPoint
from app.providers.mock.store import MOCK_ENDPOINT_ERRORS, MOCK_LOGS, MOCK_METRICS, MOCK_TRACES
from app.providers.trace_provider import TraceSpan


@dataclass
class MockDataStore:
    """Container for deterministic mock provider fixtures."""

    logs: dict[str, list[LogEntry]] = field(default_factory=dict)
    endpoint_errors: dict[tuple[str, str], list[LogEntry]] = field(default_factory=dict)
    metrics: dict[str, list[MetricPoint]] = field(default_factory=dict)
    traces: dict[str, tuple[str, float, list[TraceSpan]]] = field(default_factory=dict)

    @classmethod
    def builtin(cls) -> MockDataStore:
        """Return the built-in phase-3 fixtures."""
        return cls(
            logs={key: list(value) for key, value in MOCK_LOGS.items()},
            endpoint_errors={key: list(value) for key, value in MOCK_ENDPOINT_ERRORS.items()},
            metrics={key: list(value) for key, value in MOCK_METRICS.items()},
            traces={key: value for key, value in MOCK_TRACES.items()},
        )

    def merge(self, other: MockDataStore) -> MockDataStore:
        """Overlay another store on top of this one."""
        logs = {**self.logs, **other.logs}
        endpoint_errors = {**self.endpoint_errors, **other.endpoint_errors}
        metrics = {**self.metrics, **other.metrics}
        traces = {**self.traces, **other.traces}
        return MockDataStore(
            logs=logs,
            endpoint_errors=endpoint_errors,
            metrics=metrics,
            traces=traces,
        )
