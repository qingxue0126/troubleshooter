"""In-memory log provider implementation."""

from __future__ import annotations

from app.providers.log_provider import LogProvider, LogQueryResult
from app.providers.mock.data_store import MockDataStore


class MockLogProvider:
    """Deterministic read-only log provider backed by in-memory fixtures."""

    def __init__(self, store: MockDataStore | None = None) -> None:
        self._store = store or MockDataStore.builtin()

    def query_logs(
        self,
        service_name: str,
        environment: str,
        keywords: list[str],
        minutes: int,
    ) -> LogQueryResult:
        entries = list(self._store.logs.get(service_name, []))
        if keywords:
            lowered = [keyword.lower() for keyword in keywords]
            entries = [
                entry
                for entry in entries
                if any(keyword in entry.message.lower() for keyword in lowered)
            ]
        evidence_id = f"ev-log-{service_name}"
        return LogQueryResult(
            service_name=service_name,
            environment=environment,
            entries=entries,
            evidence_id=evidence_id,
        )

    def query_endpoint_errors(
        self,
        service_name: str,
        endpoint: str,
        limit: int,
    ) -> LogQueryResult:
        key = (service_name, endpoint)
        entries = list(self._store.endpoint_errors.get(key, []))[:limit]
        evidence_id = f"ev-endpoint-{service_name}"
        return LogQueryResult(
            service_name=service_name,
            environment="mock",
            entries=entries,
            evidence_id=evidence_id,
        )


def create_mock_log_provider(store: MockDataStore | None = None) -> LogProvider:
    """Factory for the mock log provider."""
    return MockLogProvider(store)
