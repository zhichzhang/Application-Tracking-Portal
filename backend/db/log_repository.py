from __future__ import annotations

import json

from dataclasses import dataclass
from datetime import (
    date,
    datetime,
    time,
    timedelta,
    timezone,
)
from typing import Any

from db.utils import (
    row_to_dict,
    rows_affected,
    rows_and_columns,
)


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


@dataclass(slots=True)
class StageLog:
    run_id: str
    level: str
    component: str
    event: str
    message: str

    metadata_json: str = "{}"

    created_at: str | None = None
    expires_at: str | None = None


class LogRepository:
    def __init__(
        self,
        client: Any,
    ) -> None:
        self.client = client

    # =========================================================================
    # Insert
    # =========================================================================

    def insert(
        self,
        log: StageLog,
        *,
        ttl_days: int = 7,
    ) -> None:
        created_at = (
            log.created_at
            or _sqlite_now()
        )

        expires_at = (
            log.expires_at
            or _sqlite_after_days(
                ttl_days
            )
        )

        self.client.execute(
            """
            INSERT INTO logs (
                run_id,
                created_at,
                expires_at,

                level,
                component,
                event,
                message,

                metadata_json
            )
            VALUES (
                ?, ?, ?,
                ?, ?, ?, ?,
                ?
            )
            """,
            [
                log.run_id,
                created_at,
                expires_at,

                log.level,
                log.component,
                log.event,
                log.message,

                log.metadata_json,
            ],
        )

    def write(
        self,
        *,
        run_id: str,
        level: str,
        component: str,
        event: str,
        message: str,
        metadata: dict[str, Any] | None = None,
        ttl_days: int = 7,
    ) -> None:
        self.insert(
            StageLog(
                run_id=run_id,
                level=level,
                component=component,
                event=event,
                message=message,
                metadata_json=json.dumps(
                    metadata or {},
                    ensure_ascii=False,
                ),
            ),
            ttl_days=ttl_days,
        )

    # =========================================================================
    # Read
    # =========================================================================

    def recent(
        self,
        *,
        limit: int = 100,
    ) -> list[StageLog]:
        result = self.client.execute(
            """
            SELECT
                run_id,
                created_at,
                expires_at,

                level,
                component,
                event,
                message,

                metadata_json

            FROM logs

            ORDER BY created_at DESC

            LIMIT ?
            """,
            [limit],
        )

        rows, columns = (
            rows_and_columns(result)
        )

        if not rows:
            return []

        items: list[StageLog] = []

        for row in rows:
            data = row_to_dict(
                columns,
                row,
            )

            items.append(
                StageLog(
                    run_id=data["run_id"],
                    created_at=data[
                        "created_at"
                    ],
                    expires_at=data[
                        "expires_at"
                    ],

                    level=data["level"],
                    component=data[
                        "component"
                    ],
                    event=data["event"],
                    message=data["message"],

                    metadata_json=(
                        data["metadata_json"]
                        or "{}"
                    ),
                )
            )

        return items

    # =========================================================================
    # Statistics
    # =========================================================================

    def count_events_between(
        self,
        *,
        component: str,
        event: str,
        start_at: str,
        end_at: str,
    ) -> int:
        result = self.client.execute(
            """
            SELECT COUNT(*)
            FROM logs

            WHERE component = ?
              AND event = ?
              AND created_at >= ?
              AND created_at < ?
            """,
            [
                component,
                event,
                start_at,
                end_at,
            ],
        )

        row = result.fetchone()

        if not row:
            return 0

        return int(
            row[0] or 0
        )

    def count_notify_finished_today(
        self,
        *,
        local_day: date,
        local_tz,
    ) -> int:
        start_local = datetime.combine(
            local_day,
            time.min,
            tzinfo=local_tz,
        )

        end_local = (
            start_local
            + timedelta(days=1)
        )

        return self.count_events_between(
            component="notify",
            event="notify_finished",

            start_at=(
                start_local
                .astimezone(timezone.utc)
                .strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            ),

            end_at=(
                end_local
                .astimezone(timezone.utc)
                .strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            ),
        )

    def last_successful_crawl_at(
        self,
        *,
        search_profile: str,
    ) -> datetime | None:
        result = self.client.execute(
            """
            SELECT created_at

            FROM logs

            WHERE component = 'crawler'
              AND event = 'crawl_finished'
              AND json_extract(
                    metadata_json,
                    '$.search_profile'
                  ) = ?

            ORDER BY
                datetime(created_at) DESC

            LIMIT 1
            """,
            [search_profile],
        )

        rows, _ = rows_and_columns(
            result
        )

        if not rows:
            return None

        created_at = rows[0][0]

        if created_at is None:
            return None

        parsed = datetime.strptime(
            str(created_at),
            "%Y-%m-%d %H:%M:%S",
        )

        return parsed.replace(
            tzinfo=timezone.utc
        )

    # =========================================================================
    # Cleanup
    # =========================================================================

    def delete_expired(self) -> int:
        result = self.client.execute(
            """
            DELETE FROM logs

            WHERE datetime(expires_at)
                  <= CURRENT_TIMESTAMP
            """
        )

        return rows_affected(result)