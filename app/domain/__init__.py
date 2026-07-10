"""Domain models for Troubleshooter."""

from app.domain.alert import AlertEvent, AlertSeverity
from app.domain.evidence import Evidence, EvidenceSource, EvidenceType
from app.domain.historical_case import HistoricalCase
from app.domain.investigation import (
    CaseMatchType,
    InvestigationSnapshot,
    InvestigationStatus,
    TimelineEvent,
    TimelineEventType,
)
from app.domain.report import ConfidenceLevel, InvestigationReport, MetricRow, UrgencyLevel
from app.domain.strategy import (
    InvestigationPlan,
    InvestigationStrategy,
    ToolCall,
    ToolRound,
    TracePolicy,
)
from app.domain.tool_result import ToolResult, ToolStatus
from app.domain.validation import (
    ValidationContext,
    ValidationIssue,
    ValidationLayer,
    ValidationResult,
)

__all__ = [
    "AlertEvent",
    "AlertSeverity",
    "CaseMatchType",
    "ConfidenceLevel",
    "Evidence",
    "EvidenceSource",
    "EvidenceType",
    "HistoricalCase",
    "InvestigationPlan",
    "InvestigationReport",
    "InvestigationSnapshot",
    "InvestigationStatus",
    "InvestigationStrategy",
    "MetricRow",
    "TimelineEvent",
    "TimelineEventType",
    "ToolCall",
    "ToolResult",
    "ToolRound",
    "ToolStatus",
    "TracePolicy",
    "UrgencyLevel",
    "ValidationContext",
    "ValidationIssue",
    "ValidationLayer",
    "ValidationResult",
]
