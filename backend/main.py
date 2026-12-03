from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from apis.feedback import (
    configure_feedback_api,
    router as feedback_router,
)
from apis.track import (
    configure_track_api,
    router as track_router,
)
from config import (
    JOBALERT_WEB_BASE_URL,
    NOTION_API_TOKEN,
    NOTION_DATABASE_ID,
    validate_config,
)
from db.application_repository import (
    ApplicationRepository,
)
from db.feedback_repository import (
    FeedbackRepository,
)
from db.job_repository import (
    JobRepository,
)
from db.sqlite_client import (
    sqlite_client,
)
from notion_client import (
    NotionClient,
)
from service.application_service import (
    ApplicationService,
)
from service.notion_job_tracking_service import (
    NotionJobTrackingService,
)

# =============================================================================
# Application
# =============================================================================

app = FastAPI(
    title="JobAlert Application Tracking Portal",
    version="0.1.0",
)


# =============================================================================
# CORS
# =============================================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        JOBALERT_WEB_BASE_URL,
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# Service construction
# =============================================================================

def build_application_service() -> ApplicationService:
    """
    Build the shared ApplicationService dependency graph.

    @return:
        Configured ApplicationService.
    """
    job_repository = JobRepository(
        sqlite_client
    )

    application_repository = (
        ApplicationRepository(
            sqlite_client
        )
    )

    feedback_repository = (
        FeedbackRepository(
            sqlite_client
        )
    )

    notion_client = NotionClient(
        token=NOTION_API_TOKEN,
        database_id=NOTION_DATABASE_ID,
    )

    notion_service = (
        NotionJobTrackingService(
            notion_client,
            web_base_url=JOBALERT_WEB_BASE_URL,
        )
    )

    return ApplicationService(
        job_repository=job_repository,
        application_repository=application_repository,
        feedback_repository=feedback_repository,
        notion_service=notion_service,
    )


# =============================================================================
# Startup
# =============================================================================

@app.on_event("startup")
def startup() -> None:
    """
    Initialize the Application Tracking Portal.

    @raises RuntimeError:
        If required environment configuration is missing.
    """
    validate_config()

    application_service = (
        build_application_service()
    )

    configure_track_api(
        application_service
    )

    configure_feedback_api(
        application_service
    )


# =============================================================================
# Routes
# =============================================================================

app.include_router(
    track_router
)

app.include_router(
    feedback_router
)


# =============================================================================
# Health
# =============================================================================

@app.get("/health")
def health() -> dict[str, str]:
    """
    Return a simple health status.

    @return:
        Health response.
    """
    return {
        "status": "ok"
    }