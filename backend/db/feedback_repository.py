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
class JobFeedback:
    """
    Permanent JobAlert feedback record.

    @param feedback_id:
        Permanent feedback ID.

    @param job_id:
        JobAlert internal jobs.id snapshot.

    @param source:
        Original job source snapshot.

    @param source_job_id:
        Original source-specific job ID snapshot.

    @param company:
        Company snapshot.

    @param category:
        Feedback category.

    @param comment:
        Optional detailed feedback.

    @param created_at:
        Feedback creation timestamp.
    """

    feedback_id: str
    job_id: int

    source: str
    source_job_id: str
    company: str

    category: str
    comment: str | None

    created_at: str


class FeedbackRepository:
    """
    Repository for permanent JobAlert feedback.

    Feedback is independent from job_applications because a user may
    provide feedback without ever applying.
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
    ) -> JobFeedback:
        """
        Convert a database row into JobFeedback.

        @param row_data:
            Database row as a dictionary.

        @return:
            JobFeedback instance.
        """
        return JobFeedback(
            feedback_id=str(
                row_data[
                    "feedback_id"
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

            category=str(
                row_data[
                    "category"
                ]
            ),

            comment=row_data[
                "comment"
            ],

            created_at=str(
                row_data[
                    "created_at"
                ]
            ),
        )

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
        category: str,
        comment: str | None = None,
    ) -> JobFeedback:
        """
        Create one feedback record.

        @param job_id:
            JobAlert internal jobs.id.

        @param source:
            Original job source snapshot.

        @param source_job_id:
            Original source-specific job ID snapshot.

        @param company:
            Company snapshot.

        @param category:
            Feedback category.

        @param comment:
            Optional feedback details.

        @return:
            Created JobFeedback.
        """
        feedback_id = (
            uuid4().hex
        )

        created_at = _utc_now()

        result = self.client.execute(
            """
            INSERT INTO job_feedback (
                feedback_id,

                job_id,

                source,
                source_job_id,
                company,

                category,
                comment,

                created_at
            )
            VALUES (
                ?,

                ?,

                ?, ?, ?,

                ?, ?,

                ?
            )
            """,
            [
                feedback_id,

                job_id,

                source,
                source_job_id,
                company,

                category,
                comment,

                created_at,
            ],
        )

        if rows_affected(result) != 1:
            raise RuntimeError(
                "Failed to create feedback record."
            )

        created = self.get_by_id(
            feedback_id
        )

        if created is None:
            raise RuntimeError(
                "Feedback was inserted but "
                "could not be retrieved."
            )

        return created

    # =========================================================================
    # Read
    # =========================================================================

    def get_by_id(
        self,
        feedback_id: str,
    ) -> JobFeedback | None:
        """
        Retrieve feedback by permanent ID.

        @param feedback_id:
            Permanent feedback ID.

        @return:
            JobFeedback if found, otherwise None.
        """
        result = self.client.execute(
            """
            SELECT
                feedback_id,

                job_id,

                source,
                source_job_id,
                company,

                category,
                comment,

                created_at

            FROM job_feedback

            WHERE feedback_id = ?

            LIMIT 1
            """,
            [feedback_id],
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

    def list_for_job(
        self,
        job_id: int,
    ) -> list[JobFeedback]:
        """
        Return all feedback associated with one JobAlert job.

        @param job_id:
            JobAlert internal jobs.id.

        @return:
            Feedback records ordered newest-first.
        """
        result = self.client.execute(
            """
            SELECT
                feedback_id,

                job_id,

                source,
                source_job_id,
                company,

                category,
                comment,

                created_at

            FROM job_feedback

            WHERE job_id = ?

            ORDER BY datetime(created_at) DESC
            """,
            [job_id],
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