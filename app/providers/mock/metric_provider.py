"""Mock metric provider implementation."""

from __future__ import annotations

from app.providers.metric_provider import MetricProvider, MetricPoint, MetricQueryResult
from app.providers.mock.data_store import MockDataStore


class MockMetricProvider:
    """Deterministic read-only metric provider backed by in-memory fixtures."""

    def __init__(self, store: MockDataStore | None = None) -> None:
        self._store = store or MockDataStore.builtin()

    def query_metrics(
        self,
        service_name: str,
        environment: str,
        metric_names: list[str],
    ) -> MetricQueryResult:
        available = {point.name: point for point in self._store.metrics.get(service_name, [])}
        if metric_names:
            metrics = [available[name] for name in metric_names if name in available]
        else:
            metrics = list(available.values())
        evidence_id = f"ev-metric-{service_name}"
        return MetricQueryResult(
            service_name=service_name,
            environment=environment,
            metrics=metrics,
            evidence_id=evidence_id,
        )


def create_mock_metric_provider(store: MockDataStore | None = None) -> MetricProvider:
    """Factory for the mock metric provider."""
    return MockMetricProvider(store)
