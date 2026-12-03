from __future__ import annotations

import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Sequence

from notion_client import (
    NotionAPIError,
    NotionClient,
)


class NotionJobTrackingError(RuntimeError):
    """
    Raised when JobAlert cannot create or update
    a Notion job-tracking record.
    """


@dataclass(frozen=True, slots=True)
class ProcessEvent:
    """
    Configuration for one Process database row.

    @param stage:
        Process stage. Must match one of the configured
        Notion Process Stage options.

    @param date:
        Optional event timestamp in ISO-8601 format.
        Defaults to the current UTC time when omitted.

    @param content:
        Optional Content multi-select values.

    @param interviewer:
        Optional Interviewer multi-select values.

    @param format:
        Optional Format multi-select values.

    @param notes:
        Optional Process Notes text.
    """

    stage: str
    date: str | None = None
    content: tuple[str, ...] = ()
    interviewer: tuple[str, ...] = ()
    format: tuple[str, ...] = ()
    notes: str | None = None


class NotionJobTrackingService:
    """
    Notion Job Search Records writer / tracker.

    The service is intentionally decoupled from JobAlert's
    database models.

    Page properties written by this service:

        Position
        Company
        Type
        Resume
        Status
        Created
        Updated
        Notes

    Page body:

        Job Description

    The actual Job Record structure is provided by the Notion
    data source's default template. The service does not manually
    recreate:

        Process
        HR Screening
        Tech Interview
        Algorithm
        System Design
        Application

    Process rows are created separately and are fully configurable
    through ProcessEvent.
    """

    # =========================================================================
    # Notion Job Record options
    # =========================================================================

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

    PROCESS_STAGE_VALUES = {
        "Declined",
        "Offer",
        "Interview Failed",
        "Interview Completed",
        "Interview Scheduled",
        "Interview Scheduling",
        "Assessment Failed",
        "Assessment Passed",
        "Assessment Completed",
        "Assessment Received",
        "Resume Rejected",
        "Resume Selected",
        "Application Under Review",
        "Application Submitted",
    }

    # =========================================================================
    # Template / block configuration
    # =========================================================================

    DEFAULT_TEMPLATE_TYPE = "default"

    JOB_DESCRIPTION_TITLE = (
        "Job Description"
    )

    PROCESS_DATABASE_TITLE = (
        "Process"
    )

    TEMPLATE_POLL_INTERVAL_SECONDS = 1.0
    TEMPLATE_MAX_WAIT_SECONDS = 60.0

    MAX_RICH_TEXT_LENGTH = 2000

    WORKSPACE_PATH = "/jobs"

    def __init__(
        self,
        notion_client: NotionClient,
        *,
        web_base_url: str | None = None,
    ) -> None:
        """
        Initialize the Notion job tracking service.

        @param notion_client:
            Initialized Notion API client.

        @param web_base_url:
            Base URL of the JobAlert web application.
            Used for /jobs/{job_id} workspace links.
        """
        self.notion = notion_client

        self.web_base_url = (
            web_base_url
            or os.getenv(
                "JOBALERT_WEB_BASE_URL"
            )
            or ""
        ).rstrip("/")

    # =========================================================================
    # Public validation helpers
    # =========================================================================

    @classmethod
    def normalize_type(
        cls,
        job_type: str,
    ) -> str:
        """
        Validate a Job Record Type.

        @param job_type:
            One of NG, Intern, or Non-NG.

        @return:
            Validated job type.

        @raises NotionJobTrackingError:
            If the type is unsupported.
        """
        value = (
            job_type
            or ""
        ).strip()

        if value not in cls.JOB_TYPES:
            raise NotionJobTrackingError(
                "Unsupported job type: "
                f"{value!r}. "
                f"Allowed values: "
                f"{sorted(cls.JOB_TYPES)}"
            )

        return value

    @classmethod
    def normalize_resume(
        cls,
        resume: str,
    ) -> str:
        """
        Validate a Resume option.

        @param resume:
            Resume option stored in Notion.

        @return:
            Validated resume.

        @raises NotionJobTrackingError:
            If the resume is unsupported.
        """
        value = (
            resume
            or ""
        ).strip()

        if value not in cls.RESUME_TYPES:
            raise NotionJobTrackingError(
                "Unsupported resume: "
                f"{value!r}. "
                f"Allowed values: "
                f"{sorted(cls.RESUME_TYPES)}"
            )

        return value

    @classmethod
    def normalize_status(
        cls,
        status: str,
    ) -> str:
        """
        Validate a Job Record Status.

        @param status:
            Current Job Record status.

        @return:
            Validated status.

        @raises NotionJobTrackingError:
            If the status is unsupported.
        """
        value = (
            status
            or ""
        ).strip()

        if value not in cls.STATUS_VALUES:
            raise NotionJobTrackingError(
                "Unsupported Job Record status: "
                f"{value!r}. "
                f"Allowed values: "
                f"{sorted(cls.STATUS_VALUES)}"
            )

        return value

    @classmethod
    def normalize_process_stage(
        cls,
        stage: str,
    ) -> str:
        """
        Validate a Process Stage.

        @param stage:
            Process stage.

        @return:
            Validated Process stage.

        @raises NotionJobTrackingError:
            If the stage is unsupported.
        """
        value = (
            stage
            or ""
        ).strip()

        if value not in cls.PROCESS_STAGE_VALUES:
            raise NotionJobTrackingError(
                "Unsupported Process stage: "
                f"{value!r}. "
                f"Allowed values: "
                f"{sorted(cls.PROCESS_STAGE_VALUES)}"
            )

        return value

    @staticmethod
    def sanitize_select_option(
        value: str,
    ) -> str:
        """
        Sanitize a value used as a Notion select option.

        Notion rejects commas in select option names. Replace
        them with spaces and collapse any resulting whitespace.

        @param value:
            Raw select option name.

        @return:
            Notion-compatible select option name.
        """
        return " ".join(
            (value or "")
            .replace(",", " ")
            .split()
        )

    # =========================================================================
    # Date / time
    # =========================================================================

    @staticmethod
    def _today() -> str:
        """
        Return the current UTC date.

        @return:
            ISO date string.
        """
        return (
            datetime.now(
                timezone.utc
            )
            .date()
            .isoformat()
        )

    @staticmethod
    def _now_iso() -> str:
        """
        Return the current UTC timestamp.

        @return:
            ISO-8601 timestamp with timezone.
        """
        return (
            datetime.now(
                timezone.utc
            ).isoformat(
                timespec="seconds"
            )
        )

    # =========================================================================
    # Rich text
    # =========================================================================

    @classmethod
    def _build_rich_text(
        cls,
        text: str,
    ) -> list[dict[str, Any]]:
        """
        Convert plain text into Notion rich-text objects.

        @param text:
            Text to convert.

        @return:
            Notion rich-text objects.
        """
        if not text:
            return []

        return [
            {
                "type": "text",
                "text": {
                    "content": text[
                        index:index
                        + cls.MAX_RICH_TEXT_LENGTH
                    ],
                },
            }
            for index in range(
                0,
                len(text),
                cls.MAX_RICH_TEXT_LENGTH,
            )
        ]

    # =========================================================================
    # Job Record properties
    # =========================================================================

    def build_properties(
        self,
        *,
        title: str,
        company: str,
        job_type: str,
        resume: str,
        status: str,
        notes: str | None = None,
        created_at: str | None = None,
        updated_at: str | None = None,
    ) -> dict[str, Any]:
        """
        Build the Job Search Records property payload.

        @param title:
            Job title.

        @param company:
            Company name.

        @param job_type:
            Job type. One of NG, Intern, Non-NG.

        @param resume:
            Selected resume.

        @param status:
            Current Job Record status.

        @param notes:
            Optional Job Record notes.

        @param created_at:
            Optional creation date. Defaults to today.

        @param updated_at:
            Optional update date. Defaults to today.

        @return:
            Notion page property payload.

        @raises NotionJobTrackingError:
            If any required value is invalid.
        """
        title = (
            title
            or ""
        ).strip()

        company = (
            company
            or ""
        ).strip()

        if not title:
            raise NotionJobTrackingError(
                "title is required."
            )

        if not company:
            raise NotionJobTrackingError(
                "company is required."
            )

        company = self.sanitize_select_option(
            company
        )

        if not company:
            raise NotionJobTrackingError(
                "company contains no valid "
                "Notion select option characters."
            )

        job_type = (
            self.normalize_type(
                job_type
            )
        )

        resume = (
            self.normalize_resume(
                resume
            )
        )

        status = (
            self.normalize_status(
                status
            )
        )

        return {
            "Position": {
                "title": [
                    {
                        "type": "text",
                        "text": {
                            "content": title,
                        },
                    }
                ]
            },
            "Company": {
                "select": {
                    "name": company,
                }
            },
            "Type": {
                "select": {
                    "name": job_type,
                }
            },
            "Resume": {
                "select": {
                    "name": resume,
                }
            },
            "Status": {
                "status": {
                    "name": status,
                }
            },
            "Created": {
                "date": {
                    "start": (
                        created_at
                        or self._today()
                    ),
                }
            },
            "Updated": {
                "date": {
                    "start": (
                        updated_at
                        or self._today()
                    ),
                }
            },
            "Notes": {
                "rich_text": (
                    self._build_rich_text(
                        notes or ""
                    )
                ),
            },
        }

    # =========================================================================
    # Job Description
    # =========================================================================

    @classmethod
    def _build_paragraph_blocks(
        cls,
        full_jd: str,
    ) -> list[dict[str, Any]]:
        """
        Convert a fully assembled Job Description into Notion blocks.

        Empty lines split paragraphs.
        Single line breaks are preserved inside a paragraph.

        @param full_jd:
            Fully assembled Job Description text.

        @return:
            Notion paragraph blocks.
        """
        normalized = (
            full_jd
            or ""
        ).replace(
            "\r\n",
            "\n",
        ).replace(
            "\r",
            "\n",
        ).strip()

        if not normalized:
            return []

        paragraphs = [
            paragraph.strip()
            for paragraph in normalized.split(
                "\n\n"
            )
            if paragraph.strip()
        ]

        return [
            {
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": (
                        cls._build_rich_text(
                            paragraph
                        )
                    ),
                },
            }
            for paragraph in paragraphs
        ]

    def _append_job_description(
        self,
        *,
        page_id: str,
        full_jd: str,
    ) -> str:
        """
        Append the fully assembled Job Description to the
        template's Job Description toggle.

        @param page_id:
            Notion Job Record page ID.

        @param full_jd:
            Complete Job Description text, already assembled
            by the caller.

        @return:
            Job Description toggle block ID.

        @raises NotionJobTrackingError:
            If the toggle cannot be found.
        """
        blocks = list(
            self.notion.list_block_children(
                page_id
            )
        )

        job_description_block = (
            self._find_block_by_title(
                blocks,
                self.JOB_DESCRIPTION_TITLE,
            )
        )

        if not job_description_block:
            raise NotionJobTrackingError(
                "Job Description toggle was not "
                f"found on page {page_id}."
            )

        block_id = (
            job_description_block.get(
                "id"
            )
        )

        if not block_id:
            raise NotionJobTrackingError(
                "Job Description toggle has "
                "no block ID."
            )

        children = (
            self._build_paragraph_blocks(
                full_jd
            )
        )

        if children:
            self.notion.append_block_children(
                block_id,
                children=children,
            )

        return block_id

    # =========================================================================
    # Template helpers
    # =========================================================================

    @staticmethod
    def _find_block_by_title(
        blocks: list[dict[str, Any]],
        title: str,
    ) -> dict[str, Any] | None:
        """
        Find a direct child block by visible rich-text title.

        @param blocks:
            Direct page child blocks.

        @param title:
            Expected block title.

        @return:
            Matching block or None.
        """
        expected = (
            title
            .strip()
            .casefold()
        )

        for block in blocks:
            block_type = block.get(
                "type"
            )

            if not block_type:
                continue

            payload = block.get(
                block_type,
                {},
            )

            rich_text = payload.get(
                "rich_text",
                [],
            )

            visible_text = "".join(
                item.get(
                    "plain_text",
                    "",
                )
                for item in rich_text
            ).strip()

            if (
                visible_text.casefold()
                == expected
            ):
                return block

        return None

    def _wait_for_template(
        self,
        page_id: str,
    ) -> list[dict[str, Any]]:
        """
        Wait for Notion's default template to be applied.

        @param page_id:
            Newly created page ID.

        @return:
            Direct page children after template application.
        """
        deadline = (
            time.monotonic()
            + self.TEMPLATE_MAX_WAIT_SECONDS
        )

        last_blocks: list[
            dict[str, Any]
        ] = []

        while (
            time.monotonic()
            < deadline
        ):
            blocks = list(
                self.notion.list_block_children(
                    page_id
                )
            )

            last_blocks = blocks

            if self._find_block_by_title(
                blocks,
                self.JOB_DESCRIPTION_TITLE,
            ):
                return blocks

            time.sleep(
                self.TEMPLATE_POLL_INTERVAL_SECONDS
            )

        raise NotionJobTrackingError(
            "Notion default template was not "
            "fully applied within "
            f"{self.TEMPLATE_MAX_WAIT_SECONDS:.1f}s. "
            f"page_id={page_id}, "
            f"blocks_found={len(last_blocks)}"
        )

    # =========================================================================
    # Process database helpers
    # =========================================================================

    def _find_process_database(
        self,
        page_id: str,
    ) -> dict[str, Any]:
        """
        Find the Process child database inside a Job Record page.

        @param page_id:
            Notion Job Record page ID.

        @return:
            Process child database block.

        @raises NotionJobTrackingError:
            If Process is missing.
        """
        blocks = list(
            self.notion.list_block_children(
                page_id
            )
        )

        for block in blocks:
            if (
                block.get("type")
                != "child_database"
            ):
                continue

            title = (
                block
                .get(
                    "child_database",
                    {},
                )
                .get(
                    "title",
                    "",
                )
                .strip()
            )

            if (
                title
                == self.PROCESS_DATABASE_TITLE
            ):
                return block

        raise NotionJobTrackingError(
            "Process child database was not "
            f"found on page {page_id}."
        )

    def _get_process_data_source_id(
        self,
        page_id: str,
    ) -> str:
        """
        Resolve the Process database data-source ID.

        @param page_id:
            Notion Job Record page ID.

        @return:
            Process data-source ID.
        """
        process_database = (
            self._find_process_database(
                page_id
            )
        )

        database_id = (
            process_database.get(
                "id"
            )
        )

        if not database_id:
            raise NotionJobTrackingError(
                "Process database has no ID."
            )

        data_sources = (
            self.notion.list_data_sources(
                database_id
            )
        )

        if len(data_sources) != 1:
            raise NotionJobTrackingError(
                "Expected exactly one Process "
                "data source, found "
                f"{len(data_sources)}."
            )

        data_source_id = (
            data_sources[0].get(
                "id"
            )
        )

        if not data_source_id:
            raise NotionJobTrackingError(
                "Process data source has no ID."
            )

        return data_source_id

    # =========================================================================
    # Process event payload
    # =========================================================================

    def build_process_properties(
        self,
        *,
        event: ProcessEvent,
    ) -> dict[str, Any]:
        """
        Build one Process row property payload.

        @param event:
            ProcessEvent containing all Process row values.

        @return:
            Notion Process property payload.
        """
        stage = (
            self.normalize_process_stage(
                event.stage
            )
        )

        event_at = (
            event.date
            or self._now_iso()
        )

        properties: dict[
            str,
            Any,
        ] = {
            # The Process title field is currently named N/A
            # in the user's Notion schema and is intentionally
            # left empty.
            "N/A": {
                "title": [],
            },
            "Stage": {
                "select": {
                    "name": stage,
                },
            },
            "Date": {
                "date": {
                    "start": event_at,
                },
            },
        }

        if event.content:
            properties["Content"] = {
                "multi_select": [
                    {
                        "name": value,
                    }
                    for value in event.content
                ],
            }

        if event.interviewer:
            properties["Interviewer"] = {
                "multi_select": [
                    {
                        "name": value,
                    }
                    for value in event.interviewer
                ],
            }

        if event.format:
            properties["Format"] = {
                "multi_select": [
                    {
                        "name": value,
                    }
                    for value in event.format
                ],
            }

        if event.notes:
            properties["Notes"] = {
                "rich_text": (
                    self._build_rich_text(
                        event.notes
                    )
                ),
            }

        return properties

    def create_process_event(
        self,
        *,
        page_id: str,
        event: ProcessEvent,
    ) -> dict[str, Any]:
        """
        Create one row in the Job Record's Process database.

        @param page_id:
            Notion Job Record page ID.

        @param event:
            ProcessEvent defining the row.

        @return:
            Created Process page response.
        """
        data_source_id = (
            self._get_process_data_source_id(
                page_id
            )
        )

        properties = (
            self.build_process_properties(
                event=event
            )
        )

        try:
            return self.notion.create_page(
                data_source_id=(
                    data_source_id
                ),
                properties=properties,
            )

        except NotionAPIError as exc:
            raise NotionJobTrackingError(
                "Failed to create Process event "
                f"for page {page_id}."
            ) from exc

    def create_process_events(
        self,
        *,
        page_id: str,
        events: Sequence[ProcessEvent],
    ) -> list[dict[str, Any]]:
        """
        Create multiple Process rows.

        @param page_id:
            Notion Job Record page ID.

        @param events:
            ProcessEvent objects to create in order.

        @return:
            Created Process page responses.
        """
        return [
            self.create_process_event(
                page_id=page_id,
                event=event,
            )
            for event in events
        ]

    # =========================================================================
    # Job Record create
    # =========================================================================

    def create_tracking_page(
        self,
        *,
        title: str,
        company: str,
        job_type: str,
        resume: str,
        status: str,
        notes: str | None,
        full_jd: str,
        process_events: Sequence[
            ProcessEvent
        ] = (),
    ) -> dict[str, Any]:
        """
        Create a complete Job Search Records page.

        The actual page structure comes from Notion's default
        data-source template.

        @param title:
            Job title.

        @param company:
            Company name.

        @param job_type:
            Notion Job Record type:
            NG, Intern, or Non-NG.

        @param resume:
            Selected resume.

        @param status:
            Initial Job Record status.

        @param notes:
            Optional Job Record notes.

        @param full_jd:
            Fully assembled Job Description text.
            The service preserves its paragraph and line-break
            structure when writing it into the template.

        @param process_events:
            Optional Process rows to create after the template
            is applied.

        @return:
            Dictionary containing:

                page_id
                page_url
                job_description_block_id
                template_applied
                process_events

        @raises NotionJobTrackingError:
            If page creation or template processing fails.
        """
        properties = self.build_properties(
            title=title,
            company=company,
            job_type=job_type,
            resume=resume,
            status=status,
            notes=notes,
        )

        try:
            page = self.notion.create_page(
                properties=properties,
                template={
                    "type": (
                        self.DEFAULT_TEMPLATE_TYPE
                    ),
                },
            )

        except NotionAPIError as exc:
            raise NotionJobTrackingError(
                "Failed to create Notion "
                "Job Record page."
            ) from exc

        page_id = page.get(
            "id"
        )

        if not page_id:
            raise NotionJobTrackingError(
                "Notion page creation succeeded "
                "but returned no page ID."
            )

        try:
            blocks = self._wait_for_template(
                page_id
            )

            job_description_block = (
                self._find_block_by_title(
                    blocks,
                    self.JOB_DESCRIPTION_TITLE,
                )
            )

            if not job_description_block:
                raise NotionJobTrackingError(
                    "Default template was applied "
                    "but Job Description was not found."
                )

            jd_block_id = (
                self._append_job_description(
                    page_id=page_id,
                    full_jd=full_jd,
                )
            )

            process_results = (
                self.create_process_events(
                    page_id=page_id,
                    events=process_events,
                )
                if process_events
                else []
            )

        except Exception:
            # Prevent an incomplete Notion page from remaining
            # after template or content processing fails.
            try:
                self.notion.update_page(
                    page_id,
                    archived=True,
                )
            except Exception:
                pass

            raise

        return {
            "page_id": page_id,
            "page_url": page.get(
                "url"
            ),
            "job_description_block_id": (
                jd_block_id
            ),
            "template_applied": True,
            "process_events": (
                process_results
            ),
        }

    # =========================================================================
    # Job Record update
    # =========================================================================

    def update_tracking_page(
        self,
        *,
        page_id: str,
        title: str,
        company: str,
        job_type: str,
        resume: str,
        status: str,
        notes: str | None,
    ) -> dict[str, Any]:
        """
        Update Job Search Records properties.

        @param page_id:
            Existing Notion Job Record page ID.

        @param title:
            Job title.

        @param company:
            Company name.

        @param job_type:
            Job Record type.

        @param resume:
            Selected resume.

        @param status:
            New Job Record status.

        @param notes:
            Updated notes.

        @return:
            Notion page response.
        """
        properties = self.build_properties(
            title=title,
            company=company,
            job_type=job_type,
            resume=resume,
            status=status,
            notes=notes,
            updated_at=self._today(),
        )

        try:
            return self.notion.update_page(
                page_id,
                properties=properties,
            )

        except NotionAPIError as exc:
            raise NotionJobTrackingError(
                "Failed to update Notion "
                f"Job Record {page_id}."
            ) from exc

    # =========================================================================
    # Application submission convenience
    # =========================================================================

    def mark_application_submitted(
        self,
        *,
        page_id: str,
        application_url: str | None = None,
        submitted_at: str | None = None,
    ) -> dict[str, Any]:
        """
        Add an Application Submitted Process event.

        This method does not change the Job Record Status.
        The caller explicitly controls Status through
        update_tracking_page().

        @param page_id:
            Existing Notion Job Record page ID.

        @param application_url:
            Final application URL.

        @param submitted_at:
            Submission timestamp in ISO-8601 format.

        @return:
            Created Process row.
        """
        event = ProcessEvent(
            stage="Application Submitted",
            date=(
                submitted_at
                or self._now_iso()
            ),
            notes=None,
        )

        # Application URL is stored in Process Notes.
        if application_url:
            event = ProcessEvent(
                stage=event.stage,
                date=event.date,
                content=event.content,
                interviewer=event.interviewer,
                format=event.format,
                notes=application_url,
            )

        return self.create_process_event(
            page_id=page_id,
            event=event,
        )