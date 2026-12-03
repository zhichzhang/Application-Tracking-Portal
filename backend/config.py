from __future__ import annotations

import os

from dotenv import load_dotenv


# =============================================================================
# Environment
# =============================================================================

load_dotenv(
    override=True
)


# =============================================================================
# Turso
# =============================================================================

TURSO_DATABASE_URL = os.getenv(
    "TURSO_DATABASE_URL"
)

TURSO_AUTH_TOKEN = os.getenv(
    "TURSO_AUTH_TOKEN"
)


# =============================================================================
# Notion
# =============================================================================

NOTION_API_TOKEN = os.getenv(
    "NOTION_API_TOKEN"
)

NOTION_DATABASE_ID = os.getenv(
    "NOTION_DATABASE_ID"
)


# =============================================================================
# Application Tracking Portal
# =============================================================================

JOBALERT_WEB_BASE_URL = (
    os.getenv(
        "JOBALERT_WEB_BASE_URL",
        "http://localhost:5173",
    )
    .strip()
    .rstrip("/")
)

JOBALERT_API_BASE_URL = (
    os.getenv(
        "JOBALERT_API_BASE_URL",
        "http://localhost:8000",
    )
    .strip()
    .rstrip("/")
)

# =============================================================================
# Authentication
# =============================================================================

PORTAL_ACCESS_TOKEN = (
    os.getenv(
        "PORTAL_ACCESS_TOKEN"
    )
    or ""
).strip()

PORTAL_TOKEN_TTL_DAYS = int(
    os.getenv(
        "PORTAL_TOKEN_TTL_DAYS",
        "30",
    )
)


# =============================================================================
# Validation
# =============================================================================

def validate_config() -> None:
    """
    Validate required Application Tracking Portal configuration.

    This function should be called when the FastAPI application starts.

    @raises RuntimeError:
        If a required server-side environment variable is missing.
    """
    required = {
        "TURSO_DATABASE_URL": (
            TURSO_DATABASE_URL
        ),
        "TURSO_AUTH_TOKEN": (
            TURSO_AUTH_TOKEN
        ),
        "NOTION_API_TOKEN": (
            NOTION_API_TOKEN
        ),
        "NOTION_DATABASE_ID": (
            NOTION_DATABASE_ID
        ),
        "PORTAL_ACCESS_TOKEN": (
            PORTAL_ACCESS_TOKEN
        ),
    }

    missing = [
        name
        for name, value in required.items()
        if not value
    ]

    if missing:
        raise RuntimeError(
            "Missing required environment "
            "variables: "
            + ", ".join(missing)
        )