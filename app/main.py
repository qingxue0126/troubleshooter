"""Application entry point and FastAPI factory."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.alerts import router as alerts_router
from app.api.demo import router as demo_router
from app.api.health import router as health_router
from app.api.investigations import router as investigations_router
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.repositories.memory_investigation_repository import MemoryInvestigationRepository
from app.services.investigation_service import InvestigationService

_repository = MemoryInvestigationRepository()
_investigation_service = InvestigationService(_repository)


def get_app_repository() -> MemoryInvestigationRepository:
    return _repository


def get_app_investigation_service() -> InvestigationService:
    return _investigation_service


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger = get_logger(__name__)

    app = FastAPI(title=settings.app_name, version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(alerts_router)
    app.include_router(investigations_router)
    app.include_router(demo_router)

    @app.on_event("startup")
    async def on_startup() -> None:
        logger.info("api_started", app_env=settings.app_env)

    return app


def bootstrap() -> None:
    """Load settings, configure logging, and emit a startup event."""
    settings = get_settings()
    configure_logging(settings.log_level)
    logger = get_logger(__name__)
    logger.info(
        "application_started",
        app_name=settings.app_name,
        app_env=settings.app_env,
        log_level=settings.log_level,
    )


def main() -> None:
    """CLI entry point."""
    bootstrap()


app = create_app()


if __name__ == "__main__":
    main()
