"""Alert investigation API."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException

from app.api.schemas import AlertSubmitRequest, InvestigationDetailResponse, TimelineEventResponse
from app.domain.alert import AlertEvent, AlertSeverity
from app.services.investigation_service import InvestigationService

router = APIRouter(prefix="/api/v1/alerts", tags=["alerts"])


def get_investigation_service() -> InvestigationService:
    from app.main import get_app_investigation_service

    return get_app_investigation_service()


@router.post("/investigate", response_model=InvestigationDetailResponse)
def investigate_alert(
    body: AlertSubmitRequest,
    service: InvestigationService = Depends(get_investigation_service),
) -> InvestigationDetailResponse:
    try:
        alert = AlertEvent(
            event_id=body.event_id or f"evt-{uuid.uuid4().hex[:10]}",
            service_name=body.service_name,
            alert_type=body.alert_type,
            severity=AlertSeverity(body.severity),
            environment=body.environment,
            endpoint=body.endpoint,
            trace_id=body.trace_id,
            error_message=body.error_message,
            occurred_at=body.occurred_at or datetime.now(tz=UTC),
            labels=body.labels,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    snapshot = service.investigate(alert, scenario_id=body.scenario_id)
    return _to_detail(snapshot)


def _to_detail(snapshot: object) -> InvestigationDetailResponse:
    from app.domain.investigation import InvestigationSnapshot

    assert isinstance(snapshot, InvestigationSnapshot)
    report_dict = snapshot.draft_report.model_dump() if snapshot.draft_report else None
    return InvestigationDetailResponse(
        investigation_id=snapshot.investigation_id,
        status=snapshot.status.value,
        alert=snapshot.alert.model_dump(mode="json"),
        normalized_environment=snapshot.normalized_environment,
        strategy_id=snapshot.matched_strategy.strategy_id if snapshot.matched_strategy else None,
        tool_results=[item.model_dump(mode="json") for item in snapshot.tool_results],
        report=report_dict,
        rendered_report=snapshot.rendered_report,
        timeline=[
            TimelineEventResponse(
                event_type=event.event_type.value,
                timestamp=event.timestamp,
                summary=event.summary,
                metadata=event.metadata,
            )
            for event in snapshot.timeline
        ],
        requires_human_review=snapshot.requires_human_review,
        started_at=snapshot.started_at,
        finished_at=snapshot.finished_at,
    )
