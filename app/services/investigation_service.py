"""Demo investigation orchestration without LLM — tools + strategy only."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.environment import EnvironmentNormalizer
from app.core.execution_policy import load_execution_policy
from app.core.service_access import ServiceAccessRegistry
from app.domain.alert import AlertEvent
from app.domain.evidence import Evidence, EvidenceSource, EvidenceType
from app.domain.investigation import (
    CaseMatchType,
    InvestigationSnapshot,
    InvestigationStatus,
    TimelineEvent,
    TimelineEventType,
)
from app.domain.report import (
    ConfidenceLevel,
    InvestigationReport,
    MetricRow,
    UrgencyLevel,
)
from app.domain.tool_result import ToolResult, ToolStatus
from app.providers.mock import create_mock_tools
from app.providers.mock.data_store import MockDataStore
from app.repositories.memory_investigation_repository import MemoryInvestigationRepository
from app.services.demo_loader import load_combined_demo_store, load_scenario_store
from app.strategies.selector import StrategySelector
from app.tools.executor import ToolExecutor


class InvestigationService:
    """Run a deterministic tool-based investigation for demo and frontend use."""

    def __init__(
        self,
        repository: MemoryInvestigationRepository,
        selector: StrategySelector | None = None,
        normalizer: EnvironmentNormalizer | None = None,
        service_registry: ServiceAccessRegistry | None = None,
    ) -> None:
        self._repository = repository
        self._selector = selector or StrategySelector.from_config_dir()
        self._normalizer = normalizer or EnvironmentNormalizer.from_config_dir()
        self._service_registry = service_registry or ServiceAccessRegistry.from_config_dir()
        self._policy = load_execution_policy()

    def investigate(self, alert: AlertEvent, scenario_id: str | None = None) -> InvestigationSnapshot:
        investigation_id = f"inv-{uuid.uuid4().hex[:12]}"
        started_at = datetime.now(tz=UTC)
        timeline: list[TimelineEvent] = []

        def add_event(event_type: TimelineEventType, summary: str, metadata: dict[str, Any] | None = None) -> None:
            timeline.append(
                TimelineEvent(
                    event_type=event_type,
                    timestamp=datetime.now(tz=UTC),
                    summary=summary,
                    metadata=metadata or {},
                )
            )

        add_event(TimelineEventType.ALERT_RECEIVED, f"收到告警 {alert.event_id}")

        normalized = self._normalizer.normalize(alert.environment)
        add_event(
            TimelineEventType.ENV_NORMALIZED,
            f"环境标准化: {alert.environment} -> {normalized.canonical_name}",
            {"log_env": normalized.log_env, "metric_env": normalized.metric_env},
        )

        strategy = self._selector.select(alert)
        add_event(
            TimelineEventType.STRATEGY_LOADED,
            f"加载策略 {strategy.strategy_id}",
            {"allowed_tools": strategy.allowed_tools},
        )

        store = self._resolve_store(alert, scenario_id)
        executor = ToolExecutor(policy=self._policy)
        executor.register_many(create_mock_tools(store=store))

        allowed_tools = self._service_registry.resolve_allowed_tools(alert.service_name, strategy)
        if not allowed_tools:
            allowed_tools = list(strategy.allowed_tools)

        parallel_calls: list[tuple[str, dict[str, Any]]] = []
        env_code = normalized.metric_env
        if "query_logs" in allowed_tools:
            parallel_calls.append(
                (
                    "query_logs",
                    {
                        "service_name": alert.service_name,
                        "environment": env_code,
                        "keywords": strategy.log_keywords,
                        "minutes": 30,
                    },
                )
            )
        if "query_metrics" in allowed_tools:
            parallel_calls.append(
                (
                    "query_metrics",
                    {
                        "service_name": alert.service_name,
                        "environment": env_code,
                        "metrics": strategy.default_metrics,
                    },
                )
            )

        add_event(TimelineEventType.PLAN_CREATED, f"第一轮并行工具: {[name for name, _ in parallel_calls]}")
        tool_results = executor.execute_parallel(parallel_calls, allowed_tools=allowed_tools)
        for result in tool_results:
            self._add_tool_timeline(add_event, result)

        if (
            "query_endpoint_errors" in allowed_tools
            and alert.endpoint
            and alert.endpoint != "/"
            and self._service_registry.is_endpoint_allowed(alert.service_name, alert.endpoint)
        ):
            endpoint_result = executor.execute(
                "query_endpoint_errors",
                {"service_name": alert.service_name, "endpoint": alert.endpoint},
                allowed_tools=allowed_tools,
            )
            tool_results.append(endpoint_result)
            self._add_tool_timeline(add_event, endpoint_result)

        trace_id = alert.trace_id
        if not trace_id:
            for result in tool_results:
                if result.data and isinstance(result.data, dict):
                    ids = result.data.get("trace_ids")
                    if isinstance(ids, list) and ids:
                        trace_id = str(ids[0])
                        break

        if trace_id and "query_trace" in allowed_tools:
            trace_result = executor.execute(
                "query_trace",
                {"trace_id": trace_id},
                allowed_tools=allowed_tools,
            )
            tool_results.append(trace_result)
            self._add_tool_timeline(add_event, trace_result)

        evidences = self._build_evidences(tool_results)
        report = self._build_report(alert, strategy.strategy_id, tool_results, evidences)
        add_event(TimelineEventType.REPORT_GENERATED, "生成结构化排查报告")

        finished_at = datetime.now(tz=UTC)
        add_event(TimelineEventType.COMPLETED, "排查完成")

        snapshot = InvestigationSnapshot(
            investigation_id=investigation_id,
            alert=alert,
            normalized_environment=normalized.canonical_name,
            fingerprint=None,
            case_match_type=CaseMatchType.NONE,
            matched_strategy=strategy,
            tool_results=tool_results,
            evidences=evidences,
            draft_report=report,
            rendered_report=_render_report_markdown(report),
            status=InvestigationStatus.COMPLETED,
            requires_human_review=strategy.requires_human_confirmation,
            started_at=started_at,
            finished_at=finished_at,
            timeline=timeline,
        )
        self._repository.save(snapshot)
        return snapshot

    @staticmethod
    def _resolve_store(alert: AlertEvent, scenario_id: str | None) -> MockDataStore:
        if scenario_id:
            return load_combined_demo_store().merge(load_scenario_store(scenario_id))
        scenario_hint = alert.labels.get("scenario")
        if scenario_hint:
            return load_combined_demo_store().merge(load_scenario_store(scenario_hint))
        return load_combined_demo_store()

    @staticmethod
    def _add_tool_timeline(
        add_event: Any,
        result: ToolResult,
    ) -> None:
        if result.status == ToolStatus.SUCCESS:
            event_type = TimelineEventType.TOOL_COMPLETED
        elif result.status == ToolStatus.TIMEOUT:
            event_type = TimelineEventType.TOOL_TIMEOUT
        else:
            event_type = TimelineEventType.TOOL_FAILED
        add_event(
            event_type,
            f"{result.tool_name}: {result.message}",
            {"duration_ms": result.duration_ms, "status": result.status.value},
        )

    @staticmethod
    def _build_evidences(tool_results: list[ToolResult]) -> list[Evidence]:
        evidences: list[Evidence] = []
        now = datetime.now(tz=UTC)
        for result in tool_results:
            if result.status != ToolStatus.SUCCESS:
                continue
            for evidence_id in result.evidence_ids:
                source = EvidenceSource.LOG
                if "metric" in evidence_id:
                    source = EvidenceSource.METRIC
                elif "trace" in evidence_id:
                    source = EvidenceSource.TRACE
                evidences.append(
                    Evidence(
                        evidence_id=evidence_id,
                        source=source,
                        evidence_type=EvidenceType.REALTIME,
                        summary=result.message,
                        raw_reference=result.tool_name,
                        observed_at=now,
                        confidence=0.85,
                    )
                )
        return evidences

    def _build_report(
        self,
        alert: AlertEvent,
        strategy_id: str,
        tool_results: list[ToolResult],
        evidences: list[Evidence],
    ) -> InvestigationReport:
        metric_rows: list[MetricRow] = []
        root_cause = "证据不足，需人工进一步确认"
        confidence = ConfidenceLevel.LOW
        urgency = UrgencyLevel.MEDIUM

        for result in tool_results:
            if result.status != ToolStatus.SUCCESS or not result.data:
                continue
            data = result.data
            if result.tool_name == "query_metrics" and isinstance(data, dict):
                for item in data.get("metrics", []):
                    evidence_id = next((e.evidence_id for e in evidences if "metric" in e.evidence_id), "ev-metric")
                    metric_rows.append(
                        MetricRow(
                            metric_name=str(item["name"]),
                            value=item["value"],
                            unit=str(item.get("unit")) if item.get("unit") else None,
                            time_range=str(item["time_range"]),
                            evidence_id=evidence_id,
                        )
                    )
            if result.tool_name == "query_trace" and isinstance(data, dict):
                spans = data.get("spans", [])
                if spans:
                    slow = max(spans, key=lambda span: span["duration_ms"])
                    root_cause = f"调用链瓶颈位于 {slow['name']}，耗时 {slow['duration_ms']}ms"
                    confidence = ConfidenceLevel.HIGH
            if result.tool_name == "query_logs" and isinstance(data, dict):
                entries = data.get("entries", [])
                if entries and "OutOfMemoryError" in entries[0].get("message", ""):
                    root_cause = "JVM 堆内存溢出，可能存在内存泄漏或大对象堆积"
                    confidence = ConfidenceLevel.HIGH
                    urgency = UrgencyLevel.CRITICAL
                elif entries and "NullPointerException" in entries[0].get("message", ""):
                    root_cause = "部署后代码兼容性问题导致空指针异常，错误率升高"
                    confidence = ConfidenceLevel.HIGH
                    urgency = UrgencyLevel.HIGH

        path = [result.tool_name for result in tool_results if result.status == ToolStatus.SUCCESS]
        if not path:
            path = ["strategy_only"]

        return InvestigationReport(
            phenomenon=alert.error_message,
            investigation_path=path,
            metric_data=metric_rows,
            key_evidence=[evidence.evidence_id for evidence in evidences] or ["evidence-pending"],
            root_cause=root_cause,
            impact_scope=f"服务 {alert.service_name}，策略 {strategy_id}",
            urgency=urgency,
            confidence=confidence,
            remediation=[
                "基于工具证据复核根因后再执行变更",
                "如需回滚或扩容，必须人工确认后操作",
            ],
            conclusion=f"告警类型 {alert.alert_type} 的演示排查已完成，建议人工确认。",
            requires_human_confirmation=True,
        )


def _render_report_markdown(report: InvestigationReport) -> str:
    metrics_table = ""
    if report.metric_data:
        metrics_table = "| 指标 | 值 | 时间范围 |\n| --- | --- | --- |\n"
        for row in report.metric_data:
            metrics_table += f"| {row.metric_name} | {row.value} | {row.time_range} |\n"

    return (
        f"## 问题现象\n{report.phenomenon}\n\n"
        f"## 排查路径\n" + "\n".join(f"- {step}" for step in report.investigation_path) + "\n\n"
        f"## 指标数据\n{metrics_table or '无'}\n\n"
        f"## 根因分析\n{report.root_cause}\n\n"
        f"## 影响范围\n{report.impact_scope}\n\n"
        f"## 紧急程度\n{report.urgency.value}\n\n"
        f"## 置信度\n{report.confidence.value}\n\n"
        f"## 修复建议\n" + "\n".join(f"- {item}" for item in report.remediation) + "\n\n"
        f"## 结论\n{report.conclusion}\n\n"
        f"**需要人工确认**: 是"
    )
