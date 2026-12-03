from __future__ import annotations

import os
import time
from typing import Any, Iterator

import requests
from dotenv import load_dotenv


load_dotenv(
    override=True
)


class NotionAPIError(
    RuntimeError
):
    """
    Raised when a Notion API request fails.
    """


class NotionClient:
    """
    Thin REST client for the Notion API.

    Responsibilities:
        - authentication
        - database discovery
        - data source discovery
        - schema retrieval
        - data source querying
        - page retrieval
        - page creation
        - page updates
        - basic retry / rate-limit handling

    This class intentionally contains no JobAlert-specific business logic.
    """

    BASE_URL = (
        "https://api.notion.com"
    )

    API_VERSION = (
        "2026-03-11"
    )

    DEFAULT_TIMEOUT_SECONDS = 15.0

    DEFAULT_MAX_RETRIES = 3

    MAX_PAGE_SIZE = 100

    def __init__(
        self,
        *,
        token: str | None = None,
        database_id: str | None = None,
        timeout_seconds: float = (
            DEFAULT_TIMEOUT_SECONDS
        ),
        max_retries: int = (
            DEFAULT_MAX_RETRIES
        ),
    ) -> None:
        self.token = (
            token
            or os.getenv(
                "NOTION_API_TOKEN"
            )
        )

        self.database_id = (
            database_id
            or os.getenv(
                "NOTION_DATABASE_ID"
            )
        )

        if not self.token:
            raise ValueError(
                "NOTION_API_TOKEN is not configured."
            )

        if not self.database_id:
            raise ValueError(
                "NOTION_DATABASE_ID is not configured."
            )

        if timeout_seconds <= 0:
            raise ValueError(
                "timeout_seconds must be > 0."
            )

        if max_retries < 0:
            raise ValueError(
                "max_retries must be >= 0."
            )

        self.timeout_seconds = (
            timeout_seconds
        )

        self.max_retries = (
            max_retries
        )

        self.session = (
            requests.Session()
        )

        self.session.headers.update(
            {
                "Authorization": (
                    f"Bearer {self.token}"
                ),
                "Notion-Version": (
                    self.API_VERSION
                ),
                "Content-Type": (
                    "application/json"
                ),
            }
        )

        self._data_source_id: (
            str | None
        ) = None

        self._schema: (
            dict[str, Any] | None
        ) = None

    # =========================================================================
    # HTTP
    # =========================================================================

    def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Execute a Notion API request.

        Retries:
            - network failures
            - HTTP 429 rate limits

        Other HTTP errors fail immediately.
        """

        url = (
            f"{self.BASE_URL}"
            f"{path}"
        )

        last_exception: (
            Exception | None
        ) = None

        for attempt in range(
            self.max_retries + 1
        ):
            try:
                response = (
                    self.session.request(
                        method=method,
                        url=url,
                        json=json,
                        params=params,
                        timeout=(
                            self.timeout_seconds
                        ),
                    )
                )

            except requests.RequestException as exc:
                last_exception = exc

                if (
                    attempt
                    >= self.max_retries
                ):
                    raise NotionAPIError(
                        "Notion API request failed "
                        f"after retries: "
                        f"{method} {path}"
                    ) from exc

                time.sleep(
                    2 ** attempt
                )

                continue

            # -----------------------------------------------------------------
            # Rate limit
            # -----------------------------------------------------------------

            if response.status_code == 429:
                if (
                    attempt
                    >= self.max_retries
                ):
                    raise NotionAPIError(
                        "Notion API rate limit "
                        "persisted after retries: "
                        f"{method} {path}"
                    )

                retry_after = (
                    response.headers.get(
                        "Retry-After"
                    )
                )

                try:
                    delay = float(
                        retry_after
                    )

                except (
                    TypeError,
                    ValueError,
                ):
                    delay = float(
                        2 ** attempt
                    )

                time.sleep(
                    max(
                        delay,
                        0.5,
                    )
                )

                continue

            # -----------------------------------------------------------------
            # Success
            # -----------------------------------------------------------------

            if response.ok:
                if not response.content:
                    return {}

                try:
                    return response.json()

                except ValueError as exc:
                    raise NotionAPIError(
                        "Notion API returned a "
                        "non-JSON success response: "
                        f"{method} {path}"
                    ) from exc

            # -----------------------------------------------------------------
            # Error
            # -----------------------------------------------------------------

            try:
                payload = (
                    response.json()
                )

            except ValueError:
                payload = {
                    "message": response.text
                }

            code = (
                payload.get(
                    "code"
                )
            )

            message = (
                payload.get(
                    "message"
                )
                or response.text
            )

            error = (
                "Notion API request failed: "
                f"{method} {path} "
                f"status={response.status_code}"
            )

            if code:
                error += (
                    f" code={code}"
                )

            error += (
                f" message={message}"
            )

            raise NotionAPIError(
                error
            )

        raise NotionAPIError(
            f"Notion API request failed: "
            f"{method} {path}"
        ) from last_exception

    # =========================================================================
    # Database
    # =========================================================================

    def retrieve_database(
        self,
        database_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Retrieve the Notion database object.
        """

        database_id = (
            database_id
            or self.database_id
        )

        if not database_id:
            raise ValueError(
                "database_id is required."
            )

        return self._request(
            "GET",
            f"/v1/databases/{database_id}",
        )

    # =========================================================================
    # Data source
    # =========================================================================

    def list_data_sources(
        self,
        database_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Return the data sources belonging to a database.
        """

        database = (
            self.retrieve_database(
                database_id
            )
        )

        return list(
            database.get(
                "data_sources",
                [],
            )
        )

    def resolve_data_source_id(
        self,
        *,
        data_source_id: str | None = None,
    ) -> str:
        """
        Resolve the data source used by JobAlert.

        For the current database we expect one data source.

        An explicit data_source_id can be supplied later if the database
        grows multiple data sources.
        """

        if data_source_id:
            self._data_source_id = (
                data_source_id
            )

            return data_source_id

        if self._data_source_id:
            return (
                self._data_source_id
            )

        data_sources = (
            self.list_data_sources()
        )

        if not data_sources:
            raise NotionAPIError(
                "No data sources found for "
                f"database={self.database_id}"
            )

        if len(data_sources) > 1:
            names = [
                str(
                    item.get(
                        "name",
                        "",
                    )
                )
                for item in data_sources
            ]

            raise NotionAPIError(
                "Multiple data sources found "
                f"for database={self.database_id}: "
                f"{names}. "
                "Provide an explicit "
                "data_source_id."
            )

        resolved = (
            data_sources[0].get(
                "id"
            )
        )

        if not resolved:
            raise NotionAPIError(
                "Database data source entry "
                "does not contain an id."
            )

        self._data_source_id = (
            resolved
        )

        return resolved

    def retrieve_data_source(
        self,
        data_source_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Retrieve a data source, including its schema.
        """

        data_source_id = (
            data_source_id
            or self.resolve_data_source_id()
        )

        return self._request(
            "GET",
            f"/v1/data_sources/"
            f"{data_source_id}",
        )

    def schema(
        self,
        data_source_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Return the data source property schema.
        """

        if (
            data_source_id
            and data_source_id
            != self._data_source_id
        ):
            self._schema = None

        if self._schema is None:
            data_source = (
                self.retrieve_data_source(
                    data_source_id
                )
            )

            properties = (
                data_source.get(
                    "properties"
                )
            )

            if not isinstance(
                properties,
                dict,
            ):
                raise NotionAPIError(
                    "Notion data source did not "
                    "return a valid properties schema."
                )

            self._schema = properties

        return self._schema

    # =========================================================================
    # Data source query
    # =========================================================================

    def query_pages(
        self,
        *,
        data_source_id: str | None = None,
        filter_: dict[str, Any] | None = None,
        sorts: list[dict[str, Any]] | None = None,
        page_size: int = MAX_PAGE_SIZE,
    ) -> Iterator[
        dict[str, Any]
    ]:
        """
        Iterate through pages in a data source.

        Pagination uses Notion's opaque cursor. The cursor is passed through
        unchanged and is never interpreted.
        """

        if page_size <= 0:
            raise ValueError(
                "page_size must be > 0."
            )

        page_size = min(
            page_size,
            self.MAX_PAGE_SIZE,
        )

        data_source_id = (
            data_source_id
            or self.resolve_data_source_id()
        )

        start_cursor: (
            str | None
        ) = None

        while True:
            body: dict[str, Any] = {
                "page_size": page_size,
            }

            if start_cursor:
                body[
                    "start_cursor"
                ] = start_cursor

            if filter_ is not None:
                body[
                    "filter"
                ] = filter_

            if sorts:
                body[
                    "sorts"
                ] = sorts

            response = self._request(
                "POST",
                (
                    f"/v1/data_sources/"
                    f"{data_source_id}/query"
                ),
                json=body,
            )

            results = (
                response.get(
                    "results",
                    [],
                )
            )

            if not isinstance(
                results,
                list,
            ):
                raise NotionAPIError(
                    "Invalid results returned "
                    "from Notion data source query."
                )

            yield from results

            if not response.get(
                "has_more",
                False,
            ):
                break

            next_cursor = (
                response.get(
                    "next_cursor"
                )
            )

            if not next_cursor:
                break

            start_cursor = (
                next_cursor
            )

    # =========================================================================
    # Pages
    # =========================================================================

    def retrieve_page(
        self,
        page_id: str,
    ) -> dict[str, Any]:
        """
        Retrieve one Notion page and its properties.
        """

        if not page_id:
            raise ValueError(
                "page_id is required."
            )

        return self._request(
            "GET",
            f"/v1/pages/{page_id}",
        )

    def create_page(
            self,
            *,
            properties: dict[str, Any],
            children: list[dict[str, Any]] | None = None,
            data_source_id: str | None = None,
            template: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Create a Notion page.

        Either:
            - create a page with explicit children, or
            - create a page from a Notion template.

        When a template is provided, Notion does not allow `children`
        in the same create request.
        """
        if not properties:
            raise ValueError(
                "properties must not be empty."
            )

        data_source_id = (
                data_source_id
                or self.resolve_data_source_id()
        )

        if template is not None and children:
            raise ValueError(
                "Notion does not allow `children` "
                "when creating a page with a template."
            )

        body: dict[str, Any] = {
            "parent": {
                "type": "data_source_id",
                "data_source_id": data_source_id,
            },
            "properties": properties,
        }

        if template is not None:
            template_type = template.get(
                "type"
            )

            if template_type not in {
                "default",
                "template_id",
            }:
                raise ValueError(
                    "Unsupported Notion template type: "
                    f"{template_type!r}"
                )

            body["template"] = template

        elif children:
            body["children"] = children

        return self._request(
            "POST",
            "/v1/pages",
            json=body,
        )

    def update_page(
        self,
        page_id: str,
        *,
        properties: dict[str, Any] | None = None,
        archived: bool | None = None,
    ) -> dict[str, Any]:
        """
        Update page properties and/or move the page to trash.
        """

        if not page_id:
            raise ValueError(
                "page_id is required."
            )

        if (
            properties is None
            and archived is None
        ):
            raise ValueError(
                "At least one update must "
                "be provided."
            )

        body: dict[str, Any] = {}

        if properties is not None:
            body[
                "properties"
            ] = properties

        if archived is not None:
            body[
                "in_trash"
            ] = archived

        return self._request(
            "PATCH",
            f"/v1/pages/{page_id}",
            json=body,
        )

    def append_block_children(
            self,
            block_id: str,
            *,
            children: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Append child blocks to a Notion block or page.
        """
        if not block_id:
            raise ValueError(
                "block_id is required."
            )

        if not children:
            raise ValueError(
                "children must not be empty."
            )

        return self._request(
            "PATCH",
            f"/v1/blocks/{block_id}/children",
            json={
                "children": children,
            },
        )

    def list_block_children(
            self,
            block_id: str,
            *,
            page_size: int = 100,
    ) -> Iterator[dict[str, Any]]:
        """
        Iterate through direct children of a page/block.
        """
        if not block_id:
            raise ValueError(
                "block_id is required."
            )

        page_size = min(
            max(page_size, 1),
            self.MAX_PAGE_SIZE,
        )

        start_cursor: str | None = None

        while True:
            params: dict[str, Any] = {
                "page_size": page_size,
            }

            if start_cursor:
                params["start_cursor"] = (
                    start_cursor
                )

            response = self._request(
                "GET",
                f"/v1/blocks/{block_id}/children",
                params=params,
            )

            results = response.get(
                "results",
                [],
            )

            if not isinstance(
                    results,
                    list,
            ):
                raise NotionAPIError(
                    "Invalid block children response."
                )

            yield from results

            if not response.get(
                    "has_more",
                    False,
            ):
                break

            start_cursor = response.get(
                "next_cursor"
            )

            if not start_cursor:
                break

    # =========================================================================
    # Cache / state
    # =========================================================================

    def clear_schema_cache(
        self,
    ) -> None:
        """
        Clear cached data source schema.
        """

        self._schema = None