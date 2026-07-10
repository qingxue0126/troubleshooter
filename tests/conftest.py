"""Shared test fixtures and factories."""

from __future__ import annotations

from datetime import UTC, datetime

from app.domain.alert import AlertEvent, AlertSeverity
from app.domain.evidence import Evidence, EvidenceSource, EvidenceType
from app.domain.investigation import InvestigationSnapshot, InvestigationStatus
from app.domain.report import ConfidenceLevel, InvestigationReport, MetricRow, UrgencyLevel
from app.domain.strategy import InvestigationPlan, ToolCall, ToolRound
from app.domain.tool_result import ToolResult, ToolStatus
from app.domain.validation import ValidationIssue, ValidationLayer, ValidationResult


def utc_now() -> datetime:
    return datetime(2026, 7, 10, 12, 0, 0, tzinfo=UTC)


def make_alert(**overrides: object) -> AlertEvent:
    data = {
        "event_id": "evt-001",
        "service_name": "gateway-service",
        "alert_type": "interface_timeout",
        "severity": AlertSeverity.WARNING,
        "environment": "production",
        "endpoint": "/api/list",
        "trace_id": None,
        "error_message": "interface timeout",
        "occurred_at": utc_now(),
        "labels": {},
    }
    data.update(overrides)
    return AlertEvent.model_validate(data)


def make_tool_result(**overrides: object) -> ToolResult:
    started = utc_now()
    finished = datetime(2026, 7, 10, 12, 0, 2, tzinfo=UTC)
    data = {
        "tool_name": "query_logs",
        "status": ToolStatus.SUCCESS,
        "message": "ok",
        "data": {"count": 1},
        "started_at": started,
        "finished_at": finished,
        "duration_ms": 2000,
        "evidence_ids": ["ev-1"],
    }
    data.update(overrides)
    return ToolResult.model_validate(data)


def make_evidence(**overrides: object) -> Evidence:
    data = {
        "evidence_id": "ev-1",
        "source": EvidenceSource.LOG,
        "evidence_type": EvidenceType.REALTIME,
        "summary": "error log found",
        "raw_reference": "demo_data/logs/sample.json",
        "observed_at": utc_now(),
        "confidence": 0.9,
        "metadata": {},
        "supporting_evidence_ids": [],
    }
    data.update(overrides)
    return Evidence.model_validate(data)


def make_report(**overrides: object) -> InvestigationReport:
    data = {
        "phenomenon": "interface timeout observed",
        "investigation_path": ["query logs", "query metrics"],
        "metric_data": [
            MetricRow(
                metric_name="service_latency",
                value=1200,
                unit="ms",
                time_range="last 30m",
                evidence_id="ev-metric-1",
            )
        ],
        "key_evidence": ["ev-1"],
        "root_cause": "slow database query",
        "impact_scope": "single endpoint",
        "urgency": UrgencyLevel.MEDIUM,
        "confidence": ConfidenceLevel.HIGH,
        "remediation": ["optimize SQL"],
        "conclusion": "likely slow query",
        "requires_human_confirmation": True,
    }
    data.update(overrides)
    return InvestigationReport.model_validate(data)


def make_plan(**overrides: object) -> InvestigationPlan:
    data = {
        "round_one_tools": [
            ToolCall(tool_name="query_logs", parameters={"minutes": 30}, round=ToolRound.FIRST),
        ],
        "rationale": "check logs first",
        "keywords": ["timeout"],
        "metrics": ["service_latency"],
    }
    data.update(overrides)
    return InvestigationPlan.model_validate(data)


def make_snapshot(**overrides: object) -> InvestigationSnapshot:
    data = {
        "investigation_id": "inv-001",
        "alert": make_alert(),
        "started_at": utc_now(),
        "status": InvestigationStatus.RECEIVED,
    }
    data.update(overrides)
    return InvestigationSnapshot.model_validate(data)


def make_validation_issue(**overrides: object) -> ValidationIssue:
    data = {
        "error_code": "MISSING_EVIDENCE",
        "field": "key_evidence",
        "reason": "missing reference",
        "correction_instruction": "add evidence",
        "layer": ValidationLayer.RULE,
    }
    data.update(overrides)
    return ValidationIssue.model_validate(data)


def make_validation_result(**overrides: object) -> ValidationResult:
    data = {"passed": True, "issues": []}
    data.update(overrides)
    return ValidationResult.model_validate(data)
