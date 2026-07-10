"""Load demo scenario fixtures from demo_data/."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from app.core.exceptions import ConfigurationError
from app.domain.alert import AlertEvent, AlertSeverity
from app.providers.log_provider import LogEntry
from app.providers.metric_provider import MetricPoint
from app.providers.mock.data_store import MockDataStore
from app.providers.trace_provider import TraceSpan


class DemoScenarioSummary(BaseModel):
    """Summary metadata for a demo scenario directory."""

    scenario_id: str
    title: str
    description: str
    service_name: str
    alert_type: str


SCENARIO_CATALOG: dict[str, DemoScenarioSummary] = {
    "gateway_timeout": DemoScenarioSummary(
        scenario_id="gateway_timeout",
        title="网关接口超时",
        description="慢 SQL 导致网关 30s 超时，Trace 显示 gorm-v2 占 99% 耗时",
        service_name="gateway-service",
        alert_type="interface_timeout",
    ),
    "oom": DemoScenarioSummary(
        scenario_id="oom",
        title="OOM 内存告警",
        description="内存持续升高，Full GC 频繁，日志出现 OutOfMemoryError",
        service_name="order-service",
        alert_type="oom",
    ),
    "rt_spike": DemoScenarioSummary(
        scenario_id="rt_spike",
        title="接口 RT 突增",
        description="QPS 正常，下游依赖 RT 明显上升",
        service_name="payment-service",
        alert_type="rt_spike",
    ),
    "error_rate_high": DemoScenarioSummary(
        scenario_id="error_rate_high",
        title="错误率升高",
        description="部署版本变化后错误率上升，日志出现兼容性问题",
        service_name="user-service",
        alert_type="error_rate_high",
    ),
}


def get_demo_root(root: Path | None = None) -> Path:
    return root or Path("demo_data") / "scenarios"


def list_demo_scenarios(root: Path | None = None) -> list[DemoScenarioSummary]:
    """Return known demo scenarios that have fixture directories."""
    demo_root = get_demo_root(root)
    result: list[DemoScenarioSummary] = []
    for scenario_id, summary in SCENARIO_CATALOG.items():
        if (demo_root / scenario_id / "alert.json").exists():
            result.append(summary)
    return result


def load_scenario_alert(scenario_id: str, root: Path | None = None) -> AlertEvent:
    """Load alert.json for a demo scenario."""
    path = get_demo_root(root) / scenario_id / "alert.json"
    if not path.exists():
        msg = f"Demo scenario not found: {scenario_id}"
        raise ConfigurationError(msg)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["severity"] = AlertSeverity(payload["severity"])
    return AlertEvent.model_validate(payload)


def load_scenario_store(scenario_id: str, root: Path | None = None) -> MockDataStore:
    """Build a MockDataStore from a single demo scenario directory."""
    scenario_dir = get_demo_root(root) / scenario_id
    if not scenario_dir.exists():
        msg = f"Demo scenario directory not found: {scenario_id}"
        raise ConfigurationError(msg)

    alert = load_scenario_alert(scenario_id, root)
    service_name = alert.service_name

    logs = _load_logs(scenario_dir / "logs.json")
    metrics_points = _load_metrics(scenario_dir / "metrics.json")
    traces = _load_traces(scenario_dir / "traces.json")
    endpoint_errors = _load_endpoint_errors(scenario_dir / "endpoint_errors.json")

    return MockDataStore(
        logs={service_name: logs},
        metrics={service_name: metrics_points},
        traces=traces,
        endpoint_errors={
            (service_name, endpoint): entries for endpoint, entries in endpoint_errors.items()
        },
    )


def load_combined_demo_store(root: Path | None = None) -> MockDataStore:
    """Merge builtin fixtures with all available demo scenario fixtures."""
    store = MockDataStore.builtin()
    for summary in list_demo_scenarios(root):
        store = store.merge(load_scenario_store(summary.scenario_id, root))
    return store


def _parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _load_logs(path: Path) -> list[LogEntry]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [
        LogEntry(
            timestamp=_parse_timestamp(item["timestamp"]),
            level=item["level"],
            message=item["message"],
            trace_id=item.get("trace_id"),
            endpoint=item.get("endpoint"),
        )
        for item in data.get("entries", [])
    ]


def _load_metrics(path: Path) -> list[MetricPoint]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [
        MetricPoint(
            name=item["name"],
            value=item["value"],
            unit=item["unit"],
            time_range=item["time_range"],
        )
        for item in data.get("metrics", [])
    ]


def _load_traces(path: Path) -> dict[str, tuple[str, float, list[TraceSpan]]]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    traces: dict[str, tuple[str, float, list[TraceSpan]]] = {}
    for trace_id, item in data.get("traces", {}).items():
        spans = [
            TraceSpan(
                name=span["name"],
                duration_ms=span["duration_ms"],
                percentage=span["percentage"],
                status=span.get("status", "OK"),
            )
            for span in item.get("spans", [])
        ]
        traces[trace_id] = (item["service_name"], item["total_duration_ms"], spans)
    return traces


def _load_endpoint_errors(path: Path) -> dict[str, list[LogEntry]]:
    if not path.exists():
        return {}
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    result: dict[str, list[LogEntry]] = {}
    for endpoint, entries in data.get("endpoint_errors", {}).items():
        result[endpoint] = [
            LogEntry(
                timestamp=_parse_timestamp(item["timestamp"]),
                level=item["level"],
                message=item["message"],
                trace_id=item.get("trace_id"),
                endpoint=item.get("endpoint", endpoint),
            )
            for item in entries
        ]
    return result
