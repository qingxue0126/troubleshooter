"""Mock trace provider implementation."""

from __future__ import annotations

from app.core.exceptions import ProviderError
from app.providers.mock.data_store import MockDataStore
from app.providers.trace_provider import TraceProvider, TraceQueryResult


class MockTraceProvider:
    """Deterministic read-only trace provider backed by in-memory fixtures."""

    def __init__(self, store: MockDataStore | None = None) -> None:
        self._store = store or MockDataStore.builtin()

    def query_trace(self, trace_id: str) -> TraceQueryResult:
        if trace_id not in self._store.traces:
            msg = f"Trace not found: {trace_id}"
            raise ProviderError(msg)
        service_name, total_duration_ms, spans = self._store.traces[trace_id]
        evidence_id = f"ev-trace-{trace_id}"
        return TraceQueryResult(
            trace_id=trace_id,
            service_name=service_name,
            total_duration_ms=total_duration_ms,
            spans=list(spans),
            evidence_id=evidence_id,
        )


def create_mock_trace_provider(store: MockDataStore | None = None) -> TraceProvider:
    """Factory for the mock trace provider."""
    return MockTraceProvider(store)
