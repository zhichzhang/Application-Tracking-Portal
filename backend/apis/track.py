from __future__ import annotations

from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from pydantic import (
    BaseModel,
    Field,
)

from service.application_service import ApplicationService
from auth import require_portal_token


router = APIRouter(
    prefix="/api/jobs",
    tags=["tracking"],
)


# =============================================================================
# Request
# =============================================================================

class TrackJobRequest(BaseModel):
    """
    User-editable values submitted from the tracking page.

    Job metadata and Job Description are resolved server-side.

    @param job_type:
        Job type selected by the user.

    @param resume:
        Resume selected by the user.

    @param status:
        Application status.

    @param notes:
        Optional notes.
    """

    job_type: Literal[
        "NG",
        "Intern",
        "Non-NG",
    ]

    resume: Literal[
        "AI Backend",
        "Backend",
        "AI Fullstack",
        "Fullstack",
    ]

    status: Literal[
        "Applied",
        "Wishlist",
        "Assessment Received",
        "Assessment Completed",
        "Interview Scheduling",
        "Interview Scheduled",
        "Interview Completed",
        "Rejected",
        "Withdraw",
        "Offer",
    ]

    notes: str | None = Field(
        default=None,
        max_length=4000,
    )


# =============================================================================
# GET response
# =============================================================================

class TrackJobDefaults(BaseModel):
    """
    Auto-filled editable values.
    """

    job_type: str | None
    resume: str
    status: str
    notes: str | None


class TrackJobResponse(BaseModel):
    """
    Lightweight data used to render the Track page.

    Job Description is intentionally excluded.

    @param job_id:
        Internal jobs.id.

    @param company:
        Company.

    @param title:
        Job title.

    @param location:
        Job location.

    @param linkedin_url:
        LinkedIn job URL.

    @param application_url:
        External application URL.

    @param defaults:
        Auto-filled tracking fields.
    """

    job_id: int

    company: str
    title: str
    location: str | None

    linkedin_url: str
    application_url: str | None

    defaults: TrackJobDefaults


# =============================================================================
# POST response
# =============================================================================

class TrackJobSubmitResponse(BaseModel):
    """
    Result after successfully creating tracking.

    @param application_id:
        Permanent application ID.

    @param job_id:
        Internal jobs.id.

    @param status:
        Saved status.

    @param notion_page_url:
        Created Notion page URL.
    """

    application_id: str
    job_id: int
    status: str
    notion_page_url: str | None


# =============================================================================
# Service dependency
# =============================================================================

_application_service: ApplicationService | None = None


def configure_track_api(
    application_service: ApplicationService,
) -> None:
    """
    Configure the shared ApplicationService.

    @param application_service:
        ApplicationService instance.
    """
    global _application_service

    _application_service = (
        application_service
    )


def _get_service() -> ApplicationService:
    """
    Return configured ApplicationService.

    @return:
        ApplicationService.
    """
    if _application_service is None:
        raise RuntimeError(
            "Track API has not been configured."
        )

    return _application_service


# =============================================================================
# GET
# =============================================================================

@router.get(
    "/{job_id}/track",
    response_model=TrackJobResponse,
    dependencies=[
        Depends(require_portal_token),
    ],
)
def get_track_page(
    job_id: int,
) -> TrackJobResponse:
    """
    Load lightweight Track page data.

    This endpoint does not load raw JD.

    @param job_id:
        Internal jobs.id.

    @return:
        Auto-filled Track page data.
    """
    service = _get_service()

    try:
        record = service.get_job(
            job_id
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    if record.job.id is None:
        raise HTTPException(
            status_code=500,
            detail="Job internal ID is missing.",
        )

    return TrackJobResponse(
        job_id=record.job.id,

        company=record.job.company,
        title=record.job.job_title,
        location=record.job.location,

        linkedin_url=(
            record.linkedin_url
        ),
        application_url=(
            record.application_url
        ),

        defaults=TrackJobDefaults(
            job_type=record.job_type,
            resume=record.resume,
            status=record.status,
            notes=record.notes,
        ),
    )


# =============================================================================
# POST
# =============================================================================

@router.post(
    "/{job_id}/track",
    response_model=TrackJobSubmitResponse,
    dependencies=[
        Depends(require_portal_token),
    ],
)
def submit_track(
    job_id: int,
    request: TrackJobRequest,
) -> TrackJobSubmitResponse:
    """
    Create application tracking and Notion Job Record.

    raw JD is loaded server-side only during this request.

    @param job_id:
        Internal jobs.id.

    @param request:
        User-editable tracking values.

    @return:
        Created tracking information.
    """
    service = _get_service()

    try:
        application = (
            service.create_application(
                job_id=job_id,
                job_type=request.job_type,
                resume=request.resume,
                status=request.status,
                notes=request.notes,
            )
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    return TrackJobSubmitResponse(
        application_id=(
            application.application_id
        ),
        job_id=(
            application.job_id
        ),
        status=(
            application.status
        ),
        notion_page_url=(
            application.notion_page_url
        ),
    )