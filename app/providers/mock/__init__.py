"""Mock provider factories."""

from __future__ import annotations

from dataclasses import dataclass

from app.providers.log_provider import LogProvider
from app.providers.metric_provider import MetricProvider
from app.providers.mock.data_store import MockDataStore
from app.providers.mock.log_provider import create_mock_log_provider
from app.providers.mock.metric_provider import create_mock_metric_provider
from app.providers.mock.trace_provider import create_mock_trace_provider
from app.providers.trace_provider import TraceProvider
from app.tools.base import ReadOnlyTool
from app.tools.endpoint_errors import QueryEndpointErrorsTool
from app.tools.logs import QueryLogsTool
from app.tools.metrics import QueryMetricsTool
from app.tools.trace import QueryTraceTool


@dataclass(frozen=True)
class MockProviders:
    """Bundle of mock read-only providers."""

    logs: LogProvider
    metrics: MetricProvider
    traces: TraceProvider


def create_mock_providers(store: MockDataStore | None = None) -> MockProviders:
    """Create the default mock provider bundle."""
    data_store = store or MockDataStore.builtin()
    return MockProviders(
        logs=create_mock_log_provider(data_store),
        metrics=create_mock_metric_provider(data_store),
        traces=create_mock_trace_provider(data_store),
    )


def create_mock_tools(
    providers: MockProviders | None = None,
    store: MockDataStore | None = None,
) -> list[ReadOnlyTool]:
    """Create read-only investigation tools wired to mock providers."""
    bundle = providers or create_mock_providers(store)
    return [
        QueryLogsTool(bundle.logs),
        QueryMetricsTool(bundle.metrics),
        QueryTraceTool(bundle.traces),
        QueryEndpointErrorsTool(bundle.logs),
    ]
