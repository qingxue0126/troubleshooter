"""Investigation query API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.api.alerts import _to_detail
from app.api.schemas import InvestigationDetailResponse, InvestigationSummaryResponse
from app.services.investigation_service import InvestigationService

router = APIRouter(prefix="/api/v1/investigations", tags=["investigations"])


def get_investigation_service() -> InvestigationService:
    from app.main import get_app_investigation_service

    return get_app_investigation_service()


@router.get("", response_model=list[InvestigationSummaryResponse])
def list_investigations(
    service: InvestigationService = Depends(get_investigation_service),
) -> list[InvestigationSummaryResponse]:
    from app.main import get_app_repository

    items = get_app_repository().list_all()
    return [
        InvestigationSummaryResponse(
            investigation_id=item.investigation_id,
            event_id=item.alert.event_id,
            service_name=item.alert.service_name,
            alert_type=item.alert.alert_type,
            status=item.status.value,
            started_at=item.started_at,
            finished_at=item.finished_at,
            requires_human_review=item.requires_human_review,
        )
        for item in items
    ]


@router.get("/{investigation_id}", response_model=InvestigationDetailResponse)
def get_investigation(
    investigation_id: str,
) -> InvestigationDetailResponse:
    from app.main import get_app_repository

    snapshot = get_app_repository().get(investigation_id)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return _to_detail(snapshot)


@router.get("/{investigation_id}/timeline", response_model=list[dict[str, object]])
def get_investigation_timeline(investigation_id: str) -> list[dict[str, object]]:
    from app.main import get_app_repository

    snapshot = get_app_repository().get(investigation_id)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return [
        {
            "event_type": event.event_type.value,
            "timestamp": event.timestamp.isoformat(),
            "summary": event.summary,
            "metadata": event.metadata,
        }
        for event in snapshot.timeline
    ]


@router.get("/{investigation_id}/report")
def get_investigation_report(investigation_id: str) -> dict[str, object]:
    from app.main import get_app_repository

    snapshot = get_app_repository().get(investigation_id)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return {
        "investigation_id": investigation_id,
        "report": snapshot.draft_report.model_dump(mode="json") if snapshot.draft_report else None,
        "rendered_report": snapshot.rendered_report,
        "requires_human_review": snapshot.requires_human_review,
    }
