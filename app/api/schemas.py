"""API request and response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AlertSubmitRequest(BaseModel):
    """Request body for submitting an alert investigation."""

    event_id: str | None = None
    service_name: str
    alert_type: str
    severity: str = "WARNING"
    environment: str = "production"
    endpoint: str | None = None
    trace_id: str | None = None
    error_message: str
    occurred_at: datetime | None = None
    labels: dict[str, str] = Field(default_factory=dict)
    scenario_id: str | None = None


class DemoScenarioResponse(BaseModel):
    scenario_id: str
    title: str
    description: str
    service_name: str
    alert_type: str


class InvestigationSummaryResponse(BaseModel):
    investigation_id: str
    event_id: str
    service_name: str
    alert_type: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    requires_human_review: bool


class TimelineEventResponse(BaseModel):
    event_type: str
    timestamp: datetime
    summary: str
    metadata: dict[str, Any]


class InvestigationDetailResponse(BaseModel):
    investigation_id: str
    status: str
    alert: dict[str, Any]
    normalized_environment: str | None
    strategy_id: str | None
    tool_results: list[dict[str, Any]]
    report: dict[str, Any] | None
    rendered_report: str | None
    timeline: list[TimelineEventResponse]
    requires_human_review: bool
    started_at: datetime
    finished_at: datetime | None
