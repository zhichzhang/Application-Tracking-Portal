from __future__ import annotations

from typing import Any, Sequence


def rows_affected(result: Any) -> int:
    """
    Return affected row count for INSERT / UPDATE / DELETE.

    turso_serverless currently exposes Cursor.rowcount.
    rows_affected is retained as a compatibility fallback.
    """
    rowcount = getattr(result, "rowcount", None)

    if rowcount is not None:
        try:
            return max(0, int(rowcount))
        except (TypeError, ValueError):
            pass

    affected = getattr(result, "rows_affected", None)

    if affected is not None:
        try:
            return max(0, int(affected))
        except (TypeError, ValueError):
            pass

    return 0


def rows_and_columns(
    result: Any,
) -> tuple[list[Any], list[str]]:
    """
    Extract rows and column names from a Turso result cursor.
    """
    if hasattr(result, "fetchall"):
        rows = list(result.fetchall())
    elif hasattr(result, "rows"):
        rows = list(getattr(result, "rows", None) or [])
    elif hasattr(result, "_rows"):
        rows = list(result._rows)
    else:
        rows = []

    if hasattr(result, "description") and result.description:
        columns = [
            description[0]
            for description in result.description
        ]
    elif hasattr(result, "columns"):
        columns = list(
            getattr(result, "columns", None) or []
        )
    else:
        columns = []

    return rows, columns


def row_to_dict(
    columns: Sequence[str],
    row: Sequence[Any],
) -> dict[str, Any]:
    return {
        column: row[index]
        for index, column in enumerate(columns)
    }