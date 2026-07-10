"""Deterministic in-memory mock data for providers."""

from __future__ import annotations

from datetime import UTC, datetime

from app.providers.log_provider import LogEntry
from app.providers.metric_provider import MetricPoint
from app.providers.trace_provider import TraceSpan

_FIXED_NOW = datetime(2026, 7, 10, 12, 0, 0, tzinfo=UTC)

MOCK_LOGS: dict[str, list[LogEntry]] = {
    "gateway-service": [
        LogEntry(
            timestamp=_FIXED_NOW,
            level="ERROR",
            message="upstream timeout after 30000ms",
            endpoint="/api/opinion/list",
            trace_id="trace-gateway-001",
        ),
    ],
    "order-service": [
        LogEntry(
            timestamp=_FIXED_NOW,
            level="ERROR",
            message="java.lang.OutOfMemoryError: Java heap space",
        ),
    ],
    "user-service": [
        LogEntry(
            timestamp=_FIXED_NOW,
            level="ERROR",
            message="NullPointerException in UserController",
            endpoint="/api/users/profile",
        ),
    ],
}

MOCK_ENDPOINT_ERRORS: dict[tuple[str, str], list[LogEntry]] = {
    ("gateway-service", "/api/opinion/list"): [
        LogEntry(
            timestamp=_FIXED_NOW,
            level="ERROR",
            message="gateway timeout",
            endpoint="/api/opinion/list",
            trace_id="trace-gateway-001",
        ),
        LogEntry(
            timestamp=_FIXED_NOW,
            level="ERROR",
            message="gateway timeout duplicate",
            endpoint="/api/opinion/list",
            trace_id="trace-gateway-001",
        ),
    ],
}

MOCK_METRICS: dict[str, list[MetricPoint]] = {
    "gateway-service": [
        MetricPoint("service_latency", 1200, "ms", "last 30m"),
        MetricPoint("service_qps", 100, "req/s", "last 30m"),
        MetricPoint("service_error_rate", 0.02, "ratio", "last 30m"),
    ],
    "order-service": [
        MetricPoint("container_memory", 92, "percent", "last 30m"),
        MetricPoint("gc_count", 45, "count", "last 30m"),
    ],
    "payment-service": [
        MetricPoint("service_latency", 850, "ms", "last 30m"),
        MetricPoint("downstream_latency", 780, "ms", "last 30m"),
    ],
}

MOCK_TRACES: dict[str, tuple[str, float, list[TraceSpan]]] = {
    "trace-gateway-001": (
        "gateway-service",
        30200.0,
        [
            TraceSpan("gateway", 200.0, 0.7),
            TraceSpan("opinion-service", 500.0, 1.6),
            TraceSpan("gorm-v2", 29900.0, 99.0, status="SLOW"),
        ],
    ),
    "trace-payment-001": (
        "payment-service",
        900.0,
        [
            TraceSpan("payment-service", 100.0, 11.1),
            TraceSpan("downstream-billing", 780.0, 86.7, status="SLOW"),
        ],
    ),
}
