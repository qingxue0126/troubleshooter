"""Demo scenario API."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.api.schemas import DemoScenarioResponse
from app.services.demo_loader import SCENARIO_CATALOG, list_demo_scenarios

router = APIRouter(prefix="/api/v1/demo", tags=["demo"])


@router.get("/scenarios", response_model=list[DemoScenarioResponse])
def get_demo_scenarios() -> list[DemoScenarioResponse]:
    return [
        DemoScenarioResponse(
            scenario_id=item.scenario_id,
            title=item.title,
            description=item.description,
            service_name=item.service_name,
            alert_type=item.alert_type,
        )
        for item in list_demo_scenarios()
    ]


@router.get("/scenarios/{scenario_id}", response_model=DemoScenarioResponse)
def get_demo_scenario(scenario_id: str) -> DemoScenarioResponse:
    if scenario_id not in SCENARIO_CATALOG:
        raise HTTPException(status_code=404, detail="Scenario not found")
    item = SCENARIO_CATALOG[scenario_id]
    return DemoScenarioResponse(
        scenario_id=item.scenario_id,
        title=item.title,
        description=item.description,
        service_name=item.service_name,
        alert_type=item.alert_type,
    )
