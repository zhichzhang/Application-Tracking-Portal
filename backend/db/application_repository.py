from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from db.sqlite_client import (
    SQLiteClient,
    sqlite_client,
)
from db.utils import (
    row_to_dict,
    rows_affected,
    rows_and_columns,
)

def _utc_now() -> str:
    """
    Return the current UTC timestamp.

    @return:
        ISO-8601 UTC timestamp.
    """
    return (
        datetime.now(
            timezone.utc
        ).isoformat(
            timespec="seconds"
        )
    )


@dataclass(slots=True)
class JobApplication:
    """
    Permanent application-tracking record.

    @param application_id:
        Permanent application identifier.

    @param job_id:
        JobAlert internal jobs.id snapshot.

    @param source:
        Original job source snapshot.

    @param source_job_id:
        Original source-specific job ID snapshot.

    @param company:
        Company snapshot.

    @param job_title:
        Job title snapshot.

    @param location:
        Location snapshot.

    @param linkedin_url:
        LinkedIn job URL.

    @param application_url:
        External application URL.

    @param job_type:
        Application/job type.

    @param resume:
        Resume selected for the application.

    @param status:
        Current application status.

    @param notes:
        Optional application notes.

    @param notion_page_id:
        Notion Job Record page ID.

    @param notion_page_url:
        Notion Job Record page URL.

    @param applied_at:
        Application submission timestamp.

    @param created_at:
        Application record creation timestamp.

    @param updated_at:
        Last modification timestamp.
    """

    application_id: str
    job_id: int

    source: str
    source_job_id: str
    company: str

    job_title: str
    location: str | None

    linkedin_url: str | None
    application_url: str | None

    job_type: str
    resume: str
    status: str
    notes: str | None

    notion_page_id: str | None
    notion_page_url: str | None

    applied_at: str | None
    created_at: str
    updated_at: str


class ApplicationRepository:
    """
    Repository for permanent application-tracking records.

    The repository uses JobAlert's internal jobs.id as the
    relationship key, but does not create a database foreign key
    because jobs are temporary and may expire independently.
    """

    def __init__(
        self,
        client: SQLiteClient | None = None,
    ) -> None:
        """
        Initialize the repository.

        @param client:
            SQLite/Turso client. Uses the shared client by default.
        """
        self.client = (
            client
            or sqlite_client
        )

    # =========================================================================
    # Helpers
    # =========================================================================

    @staticmethod
    def _from_row(
        row_data: dict[str, Any],
    ) -> JobApplication:
        """
        Convert a database row into JobApplication.

        @param row_data:
            Database row represented as a dictionary.

        @return:
            JobApplication instance.
        """
        return JobApplication(
            application_id=str(
                row_data[
                    "application_id"
                ]
            ),

            job_id=int(
                row_data[
                    "job_id"
                ]
            ),

            source=str(
                row_data[
                    "source"
                ]
            ),

            source_job_id=str(
                row_data[
                    "source_job_id"
                ]
            ),

            company=str(
                row_data[
                    "company"
                ]
            ),

            job_title=str(
                row_data[
                    "job_title"
                ]
            ),

            location=row_data[
                "location"
            ],

            linkedin_url=row_data[
                "linkedin_url"
            ],

            application_url=row_data[
                "application_url"
            ],

            job_type=str(
                row_data[
                    "job_type"
                ]
            ),

            resume=str(
                row_data[
                    "resume"
                ]
            ),

            status=str(
                row_data[
                    "status"
                ]
            ),

            notes=row_data[
                "notes"
            ],

            notion_page_id=row_data[
                "notion_page_id"
            ],

            notion_page_url=row_data[
                "notion_page_url"
            ],

            applied_at=row_data[
                "applied_at"
            ],

            created_at=str(
                row_data[
                    "created_at"
                ]
            ),

            updated_at=str(
                row_data[
                    "updated_at"
                ]
            ),
        )

    # =========================================================================
    # Read
    # =========================================================================

    def get_by_id(
        self,
        application_id: str,
    ) -> JobApplication | None:
        """
        Retrieve an application by its permanent ID.

        @param application_id:
            Permanent application ID.

        @return:
            JobApplication if found, otherwise None.
        """
        result = self.client.execute(
            """
            SELECT
                application_id,
                job_id,

                source,
                source_job_id,
                company,

                job_title,
                location,

                linkedin_url,
                application_url,

                job_type,
                resume,
                status,
                notes,

                notion_page_id,
                notion_page_url,

                applied_at,
                created_at,
                updated_at

            FROM job_applications

            WHERE application_id = ?

            LIMIT 1
            """,
            [application_id],
        )

        rows, columns = rows_and_columns(
            result
        )

        if not rows:
            return None

        return self._from_row(
            row_to_dict(
                columns,
                rows[0],
            )
        )

    def get_by_job_id(
        self,
        job_id: int,
    ) -> JobApplication | None:
        """
        Retrieve an application by JobAlert's internal job ID.

        @param job_id:
            JobAlert jobs.id.

        @return:
            JobApplication if found, otherwise None.
        """
        result = self.client.execute(
            """
            SELECT
                application_id,
                job_id,

                source,
                source_job_id,
                company,

                job_title,
                location,

                linkedin_url,
                application_url,

                job_type,
                resume,
                status,
                notes,

                notion_page_id,
                notion_page_url,

                applied_at,
                created_at,
                updated_at

            FROM job_applications

            WHERE job_id = ?

            LIMIT 1
            """,
            [job_id],
        )

        rows, columns = rows_and_columns(
            result
        )

        if not rows:
            return None

        return self._from_row(
            row_to_dict(
                columns,
                rows[0],
            )
        )

    def list_recent(
        self,
        *,
        limit: int = 50,
    ) -> list[JobApplication]:
        """
        Return recent application records.

        @param limit:
            Maximum number of records.

        @return:
            Recent applications ordered by updated_at DESC.
        """
        result = self.client.execute(
            """
            SELECT
                application_id,
                job_id,

                source,
                source_job_id,
                company,

                job_title,
                location,

                linkedin_url,
                application_url,

                job_type,
                resume,
                status,
                notes,

                notion_page_id,
                notion_page_url,

                applied_at,
                created_at,
                updated_at

            FROM job_applications

            ORDER BY datetime(updated_at) DESC

            LIMIT ?
            """,
            [limit],
        )

        rows, columns = rows_and_columns(
            result
        )

        return [
            self._from_row(
                row_to_dict(
                    columns,
                    row,
                )
            )
            for row in rows
        ]

    # =========================================================================
    # Create
    # =========================================================================

    def create(
        self,
        *,
        job_id: int,
        source: str,
        source_job_id: str,
        company: str,
        job_title: str,
        location: str | None,
        linkedin_url: str | None,
        application_url: str | None,
        job_type: str,
        resume: str,
        status: str,
        notes: str | None = None,
        notion_page_id: str | None = None,
        notion_page_url: str | None = None,
        applied_at: str | None = None,
    ) -> JobApplication:
        """
        Create one permanent application record.

        @param job_id:
            JobAlert internal jobs.id.

        @param source:
            Original job source snapshot.

        @param source_job_id:
            Original source-specific job ID snapshot.

        @param company:
            Company snapshot.

        @param job_title:
            Job title snapshot.

        @param location:
            Location snapshot.

        @param linkedin_url:
            LinkedIn job URL.

        @param application_url:
            External application URL.

        @param job_type:
            Job/application type.

        @param resume:
            Selected resume.

        @param status:
            Initial application status.

        @param notes:
            Optional notes.

        @param notion_page_id:
            Optional Notion page ID.

        @param notion_page_url:
            Optional Notion page URL.

        @param applied_at:
            Optional application submission timestamp.

        @return:
            Created JobApplication.

        @raises ValueError:
            If an application already exists for this job.
        """
        existing = self.get_by_job_id(
            job_id
        )

        if existing is not None:
            raise ValueError(
                "Application already exists "
                f"for job_id={job_id}"
            )

        application_id = (
            uuid4().hex
        )

        now = _utc_now()

        result = self.client.execute(
            """
            INSERT INTO job_applications (
                application_id,
                job_id,

                source,
                source_job_id,
                company,

                job_title,
                location,

                linkedin_url,
                application_url,

                job_type,
                resume,
                status,
                notes,

                notion_page_id,
                notion_page_url,

                applied_at,
                created_at,
                updated_at
            )
            VALUES (
                ?,
                ?,

                ?, ?, ?,

                ?, ?,

                ?, ?,

                ?, ?, ?, ?,

                ?, ?,

                ?, ?, ?
            )
            """,
            [
                application_id,
                job_id,

                source,
                source_job_id,
                company,

                job_title,
                location,

                linkedin_url,
                application_url,

                job_type,
                resume,
                status,
                notes,

                notion_page_id,
                notion_page_url,

                applied_at,
                now,
                now,
            ],
        )

        if rows_affected(result) != 1:
            raise RuntimeError(
                "Failed to create application record."
            )

        created = self.get_by_id(
            application_id
        )

        if created is None:
            raise RuntimeError(
                "Application was inserted but "
                "could not be retrieved."
            )

        return created

    # =========================================================================
    # Update
    # =========================================================================

    def update(
        self,
        application_id: str,
        *,
        job_type: str | None = None,
        resume: str | None = None,
        status: str | None = None,
        notes: str | None = None,
        notion_page_id: str | None = None,
        notion_page_url: str | None = None,
        applied_at: str | None = None,
    ) -> JobApplication | None:
        """
        Update editable application fields.

        Unspecified values keep their existing values.

        @param application_id:
            Permanent application ID.

        @param job_type:
            Optional job type.

        @param resume:
            Optional selected resume.

        @param status:
            Optional status.

        @param notes:
            Optional notes.

        @param notion_page_id:
            Optional Notion page ID.

        @param notion_page_url:
            Optional Notion page URL.

        @param applied_at:
            Optional application timestamp.

        @return:
            Updated JobApplication or None.
        """
        existing = self.get_by_id(
            application_id
        )

        if existing is None:
            return None

        updated_job_type = (
            job_type
            if job_type is not None
            else existing.job_type
        )

        updated_resume = (
            resume
            if resume is not None
            else existing.resume
        )

        updated_status = (
            status
            if status is not None
            else existing.status
        )

        updated_notes = (
            notes
            if notes is not None
            else existing.notes
        )

        updated_notion_page_id = (
            notion_page_id
            if notion_page_id is not None
            else existing.notion_page_id
        )

        updated_notion_page_url = (
            notion_page_url
            if notion_page_url is not None
            else existing.notion_page_url
        )

        updated_applied_at = (
            applied_at
            if applied_at is not None
            else existing.applied_at
        )

        updated_at = _utc_now()

        result = self.client.execute(
            """
            UPDATE job_applications
            SET
                job_type = ?,
                resume = ?,
                status = ?,
                notes = ?,

                notion_page_id = ?,
                notion_page_url = ?,

                applied_at = ?,
                updated_at = ?

            WHERE application_id = ?
            """,
            [
                updated_job_type,
                updated_resume,
                updated_status,
                updated_notes,

                updated_notion_page_id,
                updated_notion_page_url,

                updated_applied_at,
                updated_at,

                application_id,
            ],
        )

        if rows_affected(result) != 1:
            return None

        return self.get_by_id(
            application_id
        )