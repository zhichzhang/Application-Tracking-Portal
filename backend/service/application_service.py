from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from db.application_repository import (
    ApplicationRepository,
    JobApplication,
)
from db.feedback_repository import (
    FeedbackRepository,
    JobFeedback,
)
from db.job_repository import StoredJob, JobRepository
from db.sqlite_client import sqlite_client

from service.notion_job_tracking_service import (
    NotionJobTrackingService,
)


# =============================================================================
# Allowed values
# =============================================================================

JOB_TYPES = {
    "NG",
    "Intern",
    "Non-NG",
}

RESUME_TYPES = {
    "AI Backend",
    "Backend",
    "AI Fullstack",
    "Fullstack",
}

STATUS_VALUES = {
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
}

FEEDBACK_CATEGORIES = {
    "wrong_recommendation",
    "wrong_resume",
    "hard_blocker",
    "job_expired",
    "wrong_job_type",
    "wrong_work_mode",
    "other",
}


# =============================================================================
# Portal record
# =============================================================================

@dataclass(slots=True)
class JobPortalRecord:
    """
    Lightweight data used by Track and Feedback pages.

    Raw JD is intentionally excluded.
    """

    job: StoredJob

    application: JobApplication | None
    application_id: str | None

    job_type: str | None
    resume: str
    status: str
    notes: str | None

    notion_page_id: str | None
    notion_page_url: str | None

    applied_at: str | None

    linkedin_url: str
    application_url: str | None


class ApplicationService:
    """
    Business service for the Application Tracking Portal.
    """

    DEFAULT_STATUS = "Applied"

    def __init__(
        self,
        *,
        job_repository: JobRepository,
        application_repository: ApplicationRepository,
        feedback_repository: FeedbackRepository,
        notion_service: NotionJobTrackingService,
    ) -> None:
        self.job_repository = job_repository
        self.application_repository = (
            application_repository
        )
        self.feedback_repository = (
            feedback_repository
        )
        self.notion_service = (
            notion_service
        )

    # =========================================================================
    # Validation
    # =========================================================================

    @staticmethod
    def _validate_job_type(
        value: str,
    ) -> str:
        normalized = (
            value or ""
        ).strip()

        if normalized not in JOB_TYPES:
            raise ValueError(
                "Unsupported job_type: "
                f"{normalized!r}"
            )

        return normalized

    @staticmethod
    def _validate_resume(
        value: str,
    ) -> str:
        normalized = (
            value or ""
        ).strip()

        if normalized not in RESUME_TYPES:
            raise ValueError(
                "Unsupported resume: "
                f"{normalized!r}"
            )

        return normalized

    @staticmethod
    def _validate_status(
        value: str,
    ) -> str:
        normalized = (
            value or ""
        ).strip()

        if normalized not in STATUS_VALUES:
            raise ValueError(
                "Unsupported status: "
                f"{normalized!r}"
            )

        return normalized

    @staticmethod
    def _validate_feedback_category(
        value: str,
    ) -> str:
        normalized = (
            value or ""
        ).strip()

        if normalized not in FEEDBACK_CATEGORIES:
            raise ValueError(
                "Unsupported feedback category: "
                f"{normalized!r}"
            )

        return normalized

    # =========================================================================
    # Time
    # =========================================================================

    @staticmethod
    def _utc_now() -> str:
        return datetime.now(
            timezone.utc
        ).isoformat(
            timespec="seconds"
        )

    # =========================================================================
    # Raw JD
    # =========================================================================

    @staticmethod
    def _get_raw_jd(
        raw_job_id: str | None,
    ) -> dict[str, Any]:
        """
        Read raw JD only for Track submission.
        """
        if not raw_job_id:
            raise ValueError(
                "Job has no raw_job_id."
            )

        result = sqlite_client.execute(
            """
            SELECT
                raw_job_id,
                job_title,
                location,
                raw_jd

            FROM raw_jobs

            WHERE raw_job_id = ?

            LIMIT 1
            """,
            [raw_job_id],
        )

        row = result.fetchone()

        if not row:
            raise LookupError(
                "Raw job not found: "
                f"{raw_job_id}"
            )

        return {
            "raw_job_id": row[0],
            "job_title": row[1],
            "location": row[2],
            "raw_jd": row[3],
        }

    @staticmethod
    def _build_full_jd(
        *,
        title: str,
        location: str | None,
        raw_jd: str,
    ) -> str:
        title = (
            title or ""
        ).strip()

        location = (
            location or ""
        ).strip()

        raw_jd = (
            raw_jd or ""
        ).replace(
            "\r\n",
            "\n",
        ).replace(
            "\r",
            "\n",
        ).strip()

        if not title:
            raise ValueError(
                "Job title is empty."
            )

        if not raw_jd:
            raise ValueError(
                "Raw Job Description is empty."
            )

        header = [title]

        if location:
            header.append(location)

        return (
            "\n".join(header)
            + "\n\n"
            + raw_jd
        )

    # =========================================================================
    # Lightweight GET
    # =========================================================================

    def get_job(
        self,
        job_id: int,
    ) -> JobPortalRecord:
        """
        Load lightweight data for Track or Feedback.

        raw_jobs is never queried here.
        """
        job = (
            self.job_repository
            .get_by_id(
                job_id
            )
        )

        if job is None:
            raise LookupError(
                "Job not found: "
                f"{job_id}"
            )

        application = (
            self.application_repository
            .get_by_job_id(
                job_id
            )
        )

        linkedin_url = (
            job.redirect_url
            or job.page_url
        )

        if application is None:
            return JobPortalRecord(
                job=job,

                application=None,
                application_id=None,

                # Directly use GPT's stored job_type.
                job_type=job.job_type,

                resume=job.resume_type,

                status=self.DEFAULT_STATUS,

                notes=None,

                notion_page_id=None,
                notion_page_url=None,

                applied_at=None,

                linkedin_url=linkedin_url,

                application_url=(
                    job.application_url
                ),
            )

        return JobPortalRecord(
            job=job,

            application=application,
            application_id=(
                application.application_id
            ),

            job_type=application.job_type,
            resume=application.resume,
            status=application.status,
            notes=application.notes,

            notion_page_id=(
                application.notion_page_id
            ),
            notion_page_url=(
                application.notion_page_url
            ),

            applied_at=(
                application.applied_at
            ),

            linkedin_url=(
                application.linkedin_url
                or linkedin_url
            ),

            application_url=(
                application.application_url
                or job.application_url
            ),
        )

    # =========================================================================
    # Track submission
    # =========================================================================

    def create_application(
        self,
        *,
        job_id: int,
        job_type: str,
        resume: str,
        status: str,
        notes: str | None = None,
    ) -> JobApplication:
        """
        Create permanent application tracking and the Notion Job Record.

        FULL JD is loaded only here.
        """
        job = (
            self.job_repository
            .get_by_id(
                job_id
            )
        )

        if job is None:
            raise LookupError(
                "Job not found: "
                f"{job_id}"
            )

        existing = (
            self.application_repository
            .get_by_job_id(
                job_id
            )
        )

        if existing is not None:
            raise ValueError(
                "Application already exists "
                f"for job_id={job_id}"
            )

        job_type = (
            self._validate_job_type(
                job_type
            )
        )

        resume = (
            self._validate_resume(
                resume
            )
        )

        status = (
            self._validate_status(
                status
            )
        )

        raw_job = self._get_raw_jd(
            job.raw_job_id
        )

        title = (
            raw_job["job_title"]
            or job.job_title
        )

        location = (
            raw_job["location"]
            or job.location
        )

        full_jd = (
            self._build_full_jd(
                title=title,
                location=location,
                raw_jd=(
                    raw_job["raw_jd"]
                    or ""
                ),
            )
        )

        linkedin_url = (
            job.redirect_url
            or job.page_url
        )

        applied_at = (
            self._utc_now()
            if status == "Applied"
            else None
        )

        notion_page = (
            self.notion_service
            .create_tracking_page(
                title=title,
                company=job.company,
                job_type=job_type,
                resume=resume,
                status=status,
                notes=notes,
                full_jd=full_jd,
            )
        )

        if (
            status == "Applied"
            and notion_page.get("page_id")
        ):
            self.notion_service.mark_application_submitted(
                page_id=(
                    notion_page["page_id"]
                ),
                application_url=(
                    job.application_url
                ),
                submitted_at=(
                    applied_at
                ),
            )

        return (
            self.application_repository
            .create(
                job_id=job_id,

                source=job.source,
                source_job_id=(
                    job.source_job_id
                ),
                company=job.company,

                job_title=title,
                location=location,

                linkedin_url=(
                    linkedin_url
                ),
                application_url=(
                    job.application_url
                ),

                job_type=job_type,
                resume=resume,
                status=status,
                notes=notes,

                notion_page_id=(
                    notion_page.get(
                        "page_id"
                    )
                ),
                notion_page_url=(
                    notion_page.get(
                        "page_url"
                    )
                ),

                applied_at=applied_at,
            )
        )

    # =========================================================================
    # Application update
    # =========================================================================

    def update_application(
        self,
        *,
        application_id: str,
        job_type: str | None = None,
        resume: str | None = None,
        status: str | None = None,
        notes: str | None = None,
    ) -> JobApplication:
        application = (
            self.application_repository
            .get_by_id(
                application_id
            )
        )

        if application is None:
            raise LookupError(
                "Application not found: "
                f"{application_id}"
            )

        if job_type is not None:
            job_type = (
                self._validate_job_type(
                    job_type
                )
            )

        if resume is not None:
            resume = (
                self._validate_resume(
                    resume
                )
            )

        if status is not None:
            status = (
                self._validate_status(
                    status
                )
            )

        updated_job_type = (
            job_type
            if job_type is not None
            else application.job_type
        )

        updated_resume = (
            resume
            if resume is not None
            else application.resume
        )

        updated_status = (
            status
            if status is not None
            else application.status
        )

        updated_notes = (
            notes
            if notes is not None
            else application.notes
        )

        updated_applied_at = (
            application.applied_at
        )

        if (
            updated_status == "Applied"
            and updated_applied_at is None
        ):
            updated_applied_at = (
                self._utc_now()
            )

        if application.notion_page_id:
            self.notion_service.update_tracking_page(
                page_id=(
                    application.notion_page_id
                ),
                title=(
                    application.job_title
                ),
                company=(
                    application.company
                ),
                job_type=(
                    updated_job_type
                ),
                resume=(
                    updated_resume
                ),
                status=(
                    updated_status
                ),
                notes=(
                    updated_notes
                ),
            )

        updated = (
            self.application_repository
            .update(
                application_id,

                job_type=(
                    updated_job_type
                ),
                resume=(
                    updated_resume
                ),
                status=(
                    updated_status
                ),
                notes=(
                    updated_notes
                ),
                applied_at=(
                    updated_applied_at
                ),
            )
        )

        if updated is None:
            raise RuntimeError(
                "Application update failed: "
                f"{application_id}"
            )

        return updated

    # =========================================================================
    # Feedback
    # =========================================================================

    def create_feedback(
        self,
        *,
        job_id: int,
        category: str,
        comment: str | None = None,
    ) -> JobFeedback:
        """
        Store permanent feedback.

        raw_jobs is never accessed.
        """
        job = (
            self.job_repository
            .get_by_id(
                job_id
            )
        )

        if job is None:
            raise LookupError(
                "Job not found: "
                f"{job_id}"
            )

        category = (
            self._validate_feedback_category(
                category
            )
        )

        return (
            self.feedback_repository
            .create(
                job_id=job_id,
                source=job.source,
                source_job_id=(
                    job.source_job_id
                ),
                company=job.company,
                category=category,
                comment=comment,
            )
        )