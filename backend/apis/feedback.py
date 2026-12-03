from __future__ import annotations

from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from pydantic import BaseModel, Field

from service.application_service import ApplicationService
from auth import require_portal_token

router = APIRouter(
    prefix="/api/jobs",
    tags=["feedback"],
)


# =============================================================================
# Request
# =============================================================================

class FeedbackRequest(BaseModel):
    """
    User-editable feedback values submitted from the feedback page.

    Job information is resolved by the backend from job_id.

    @param category:
        Structured feedback category.

    @param comment:
        Optional explanation.
    """

    category: Literal[
        "wrong_recommendation",
        "wrong_resume",
        "hard_blocker",
        "job_expired",
        "wrong_job_type",
        "wrong_work_mode",
        "other",
    ]

    comment: str | None = Field(
        default=None,
        max_length=4000,
    )


# =============================================================================
# GET response
# =============================================================================

class FeedbackJobResponse(BaseModel):
    """
    Job information used to populate the feedback page.

    @param job_id:
        Internal JobAlert jobs.id.

    @param company:
        Company name.

    @param title:
        Job title.

    @param location:
        Job location.

    @param recommendation:
        JobAlert recommendation.

    @param resume:
        Resume recommended by JobAlert.

    @param reason:
        JobAlert recommendation reason.

    @param linkedin_url:
        LinkedIn job URL.

    @param application_url:
        External application URL.
    """

    job_id: int

    company: str
    title: str
    location: str | None

    recommendation: str
    resume: str
    reason: str

    linkedin_url: str
    application_url: str | None


# =============================================================================
# POST response
# =============================================================================

class FeedbackSubmitResponse(BaseModel):
    """
    Response returned after feedback is saved.

    @param feedback_id:
        Permanent feedback ID.

    @param job_id:
        Internal JobAlert jobs.id.

    @param category:
        Stored feedback category.
    """

    feedback_id: str
    job_id: int
    category: str


# =============================================================================
# Service dependency
# =============================================================================

_application_service: ApplicationService | None = None


def configure_feedback_api(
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
    Return the configured ApplicationService.

    @return:
        ApplicationService instance.

    @raises RuntimeError:
        If the API has not been configured.
    """
    if _application_service is None:
        raise RuntimeError(
            "Feedback API has not been configured."
        )

    return _application_service


# =============================================================================
# GET
# =============================================================================

@router.get(
    "/{job_id}/feedback",
    response_model=FeedbackJobResponse,
    dependencies=[
        Depends(require_portal_token),
    ],
)
def get_feedback_page(
    job_id: int,
) -> FeedbackJobResponse:
    """
    Load job information required by the feedback page.

    Only job_id is required.

    The backend resolves the complete job context from JobAlert data.
    The frontend uses this information to show the job being reviewed
    before the user submits feedback.

    @param job_id:
        Internal JobAlert jobs.id.

    @return:
        Auto-filled feedback-page job information.
    """
    service = _get_service()

    try:
        record = (
            service.get_job(
                job_id
            )
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    return FeedbackJobResponse(
        job_id=record.job.id,

        company=record.job.company,

        title=record.job.job_title,

        location=record.job.location,

        recommendation=(
            record.job.recommendation
        ),

        resume=(
            record.resume
        ),

        reason=(
            record.job.reason
        ),

        linkedin_url=(
            record.linkedin_url
        ),

        application_url=(
            record.application_url
        ),
    )


# =============================================================================
# POST
# =============================================================================

@router.post(
    "/{job_id}/feedback",
    response_model=FeedbackSubmitResponse,
    dependencies=[
        Depends(require_portal_token),
    ],
)
def submit_feedback(
    job_id: int,
    request: FeedbackRequest,
) -> FeedbackSubmitResponse:
    """
    Submit feedback for a JobAlert job.

    The client supplies only the feedback fields.
    Job identity and job metadata are resolved from job_id.

    @param job_id:
        Internal JobAlert jobs.id.

    @param request:
        User-selected feedback values.

    @return:
        Created feedback record.
    """
    service = _get_service()

    try:
        feedback = (
            service.create_feedback(
                job_id=job_id,
                category=request.category,
                comment=request.comment,
            )
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    return FeedbackSubmitResponse(
        feedback_id=(
            feedback.feedback_id
        ),
        job_id=(
            feedback.job_id
        ),
        category=(
            feedback.category
        ),
    )