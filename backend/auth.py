from __future__ import annotations

import secrets

from fastapi import (
    HTTPException,
    Query,
)

from config import PORTAL_ACCESS_TOKEN


def require_portal_token(
    token: str | None = Query(
        default=None,
    ),
) -> None:
    """
    Require the private Application Tracking Portal access token.

    The current implementation uses one long-lived private token.
    Token expiration is reserved for future implementation.

    @param token:
        Portal access token supplied through the query string.

    @raises HTTPException:
        If the token is missing or invalid.
    """
    if (
        not token
        or not PORTAL_ACCESS_TOKEN
        or not secrets.compare_digest(
            token,
            PORTAL_ACCESS_TOKEN,
        )
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid access token.",
        )