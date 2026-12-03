from __future__ import annotations

from dataclasses import dataclass
from datetime import (
    datetime,
    timedelta,
    timezone,
)
from typing import Any, Sequence

from db.utils import rows_and_columns, row_to_dict, rows_affected

JOB_TTL_DAYS = 90


def _sqlite_now() -> str:
    return datetime.now(
        timezone.utc
    ).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def _sqlite_after_days(
    days: int,
) -> str:
    return (
        datetime.now(
            timezone.utc
        )
        + timedelta(days=days)
    ).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def _canonical_url(
    job: "StoredJob",
) -> str:
    if job.application_url:
        return job.application_url

    if job.redirect_url:
        return job.redirect_url

    return (
        f"{job.source}:{job.source_job_id}"
    )


def _chunked(
    values: Sequence[str],
    chunk_size: int,
):
    for index in range(
        0,
        len(values),
        chunk_size,
    ):
        yield values[
            index:index + chunk_size
        ]


@dataclass(slots=True)
class StoredJob:
    """
    Stored JobAlert job.

    id is the internal JobAlert database identifier
    used by the Application Tracking Portal.
    """

    source: str
    source_job_id: str

    company: str
    job_title: str
    location: str | None

    page_url: str
    redirect_url: str
    application_url: str | None

    application_type: str
    job_type: str | None

    recommendation: str
    confidence: float
    resume_type: str
    reason: str

    evidence: str = ""

    canonical_url: str = ""
    created_at: str | None = None
    expires_at: str | None = None

    notified: bool = False
    raw_job_id: str | None = None

    id: int | None = None


class JobRepository:
    """
    Repository for JobAlert's jobs table.
    """

    def __init__(
        self,
        client: Any,
    ) -> None:
        self.client = client

    # =========================================================================
    # Mapping
    # =========================================================================

    @staticmethod
    def _build_stored_job(
        data: dict[str, Any],
    ) -> StoredJob:
        return StoredJob(
            id=int(
                data["id"]
            ),

            raw_job_id=(
                data["raw_job_id"]
            ),

            source=data["source"],
            source_job_id=data[
                "source_job_id"
            ],

            company=data["company"],
            job_title=data[
                "job_title"
            ],
            location=data[
                "location"
            ],

            page_url=data[
                "page_url"
            ],
            redirect_url=data[
                "redirect_url"
            ],
            application_url=data[
                "application_url"
            ],

            application_type=data[
                "application_type"
            ],
            job_type=data[
                "job_type"
            ],

            recommendation=data[
                "recommendation"
            ],
            confidence=float(
                data["confidence"]
            ),
            resume_type=data[
                "resume_type"
            ],
            reason=data[
                "reason"
            ],

            evidence=(
                data["evidence"]
                or ""
            ),

            canonical_url=(
                data["canonical_url"]
                or ""
            ),

            created_at=data[
                "created_at"
            ],
            expires_at=data[
                "expires_at"
            ],

            notified=bool(
                data["notified"]
            ),
        )

    # =========================================================================
    # Read
    # =========================================================================

    def get_by_id(
        self,
        job_id: int,
    ) -> StoredJob | None:
        result = self.client.execute(
            """
            SELECT
                id,
                raw_job_id,

                source,
                source_job_id,

                company,
                job_title,
                location,

                page_url,
                redirect_url,
                application_url,

                application_type,
                job_type,

                recommendation,
                confidence,
                resume_type,
                reason,
                evidence,

                canonical_url,
                created_at,
                expires_at,
                notified

            FROM jobs

            WHERE id = ?

            LIMIT 1
            """,
            [job_id],
        )

        rows, columns = (
            rows_and_columns(result)
        )

        if not rows:
            return None

        return self._build_stored_job(
            row_to_dict(
                columns,
                rows[0],
            )
        )

    def get_by_source_job_id(
        self,
        source: str,
        source_job_id: str,
    ) -> StoredJob | None:
        result = self.client.execute(
            """
            SELECT
                id,
                raw_job_id,

                source,
                source_job_id,

                company,
                job_title,
                location,

                page_url,
                redirect_url,
                application_url,

                application_type,
                job_type,

                recommendation,
                confidence,
                resume_type,
                reason,
                evidence,

                canonical_url,
                created_at,
                expires_at,
                notified

            FROM jobs

            WHERE source = ?
              AND source_job_id = ?

            LIMIT 1
            """,
            [
                source,
                source_job_id,
            ],
        )

        rows, columns = (
            rows_and_columns(result)
        )

        if not rows:
            return None

        return self._build_stored_job(
            row_to_dict(
                columns,
                rows[0],
            )
        )

    # =========================================================================
    # Exists
    # =========================================================================

    def exists(
        self,
        source: str,
        source_job_id: str,
    ) -> bool:
        result = self.client.execute(
            """
            SELECT 1
            FROM jobs
            WHERE source = ?
              AND source_job_id = ?
            LIMIT 1
            """,
            [
                source,
                source_job_id,
            ],
        )

        rows, _ = rows_and_columns(
            result
        )

        return bool(rows)

    def existing_job_ids(
        self,
        source: str,
        job_ids: list[str],
        *,
        chunk_size: int = 500,
    ) -> set[str]:
        if not job_ids:
            return set()

        existing: set[str] = set()

        for chunk in _chunked(
            job_ids,
            chunk_size,
        ):
            placeholders = ", ".join(
                ["?"] * len(chunk)
            )

            result = self.client.execute(
                f"""
                SELECT source_job_id
                FROM jobs
                WHERE source = ?
                  AND source_job_id IN (
                      {placeholders}
                  )
                """,
                [
                    source,
                    *chunk,
                ],
            )

            rows, _ = (
                rows_and_columns(
                    result
                )
            )

            for row in rows:
                if row:
                    existing.add(
                        str(row[0])
                    )

        return existing

    # =========================================================================
    # Insert
    # =========================================================================

    def _insert_one(
        self,
        job: StoredJob,
        *,
        ttl_days: int = JOB_TTL_DAYS,
    ) -> bool:
        created_at = (
            job.created_at
            or _sqlite_now()
        )

        expires_at = (
            job.expires_at
            or _sqlite_after_days(
                ttl_days
            )
        )

        canonical_url = (
            job.canonical_url
            or _canonical_url(job)
        )

        result = self.client.execute(
            """
            INSERT OR IGNORE INTO jobs (
                raw_job_id,

                source,
                source_job_id,
                canonical_url,

                company,
                job_title,
                location,

                page_url,
                redirect_url,
                application_url,

                application_type,
                job_type,

                recommendation,
                confidence,
                resume_type,
                reason,
                evidence,

                created_at,
                expires_at,
                notified
            )
            VALUES (
                ?,

                ?, ?, ?,

                ?, ?, ?,

                ?, ?, ?,

                ?, ?,

                ?, ?, ?, ?, ?,

                ?, ?, ?
            )
            """,
            [
                job.raw_job_id,

                job.source,
                job.source_job_id,
                canonical_url,

                job.company,
                job.job_title,
                job.location,

                job.page_url,
                job.redirect_url,
                job.application_url,

                job.application_type,
                job.job_type,

                job.recommendation,
                float(
                    job.confidence
                ),
                job.resume_type,
                job.reason,
                job.evidence,

                created_at,
                expires_at,

                1 if job.notified else 0,
            ],
        )

        return (
            rows_affected(result)
            > 0
        )

    def insert(
        self,
        job: StoredJob,
        *,
        ttl_days: int = JOB_TTL_DAYS,
    ) -> bool:
        return self._insert_one(
            job,
            ttl_days=ttl_days,
        )

    def insert_batch(
        self,
        jobs: list[StoredJob],
        *,
        ttl_days: int = JOB_TTL_DAYS,
    ) -> int:
        if not jobs:
            return 0

        inserted = 0

        with self.client.transaction():
            for job in jobs:
                if self._insert_one(
                    job,
                    ttl_days=ttl_days,
                ):
                    inserted += 1

        return inserted

    # =========================================================================
    # Notifications
    # =========================================================================

    def get_pending_notifications(
        self,
        *,
        limit: int = 100,
    ) -> list[StoredJob]:
        result = self.client.execute(
            """
            SELECT
                id,
                raw_job_id,

                source,
                source_job_id,

                company,
                job_title,
                location,

                page_url,
                redirect_url,
                application_url,

                application_type,
                job_type,

                recommendation,
                confidence,
                resume_type,
                reason,
                evidence,

                canonical_url,
                created_at,
                expires_at,
                notified

            FROM jobs

            WHERE notified = 0
              AND recommendation IN (
                  'Strongly Apply',
                  'Apply',
                  'Stretch'
              )
              AND datetime(expires_at)
                  > CURRENT_TIMESTAMP

            ORDER BY
                datetime(created_at) ASC,
                id ASC

            LIMIT ?
            """,
            [limit],
        )

        rows, columns = (
            rows_and_columns(result)
        )

        return [
            self._build_stored_job(
                row_to_dict(
                    columns,
                    row,
                )
            )
            for row in rows
        ]

    def mark_notified(
        self,
        source: str,
        source_job_id: str,
    ) -> bool:
        result = self.client.execute(
            """
            UPDATE jobs
            SET notified = 1

            WHERE source = ?
              AND source_job_id = ?
            """,
            [
                source,
                source_job_id,
            ],
        )

        return (
            rows_affected(result)
            > 0
        )

    # =========================================================================
    # Cleanup
    # =========================================================================

    def delete_expired(self) -> int:
        result = self.client.execute(
            """
            DELETE FROM jobs

            WHERE datetime(expires_at)
                  <= CURRENT_TIMESTAMP
            """
        )

        return rows_affected(result)