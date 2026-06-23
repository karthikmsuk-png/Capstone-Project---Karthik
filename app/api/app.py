"""FastAPI application factory."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import get_settings
from app.core.logging_config import setup_logging
from app.services.monitoring import MonitoringService

settings = get_settings()
logger = setup_logging(level=settings.log_level)
MonitoringService(settings).configure_langsmith()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Generative AI Document Assistant with RAG and LangGraph agents.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router)

    @app.on_event("startup")
    async def startup_event() -> None:
        settings.ensure_directories()
        logger.info("%s v%s started", settings.app_name, settings.app_version)

    return app
