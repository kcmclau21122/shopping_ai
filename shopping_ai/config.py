"""Application configuration loaded from .env."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Load .env from the project root (two levels up from this file)
_PROJECT_ROOT = Path(__file__).parent.parent
load_dotenv(_PROJECT_ROOT / ".env")


@dataclass
class Settings:
    database_url: str
    amazon_prime_enabled: bool
    request_timeout: int
    user_agent: str
    log_level: str

    # Default flat shipping cost for online stores that don't specify one
    default_flat_shipping: float = field(default=6.99)


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings(
            database_url=os.environ.get(
                "DATABASE_URL",
                "postgresql://shopping_ai:password@localhost:5432/shopping_ai",
            ),
            amazon_prime_enabled=os.environ.get("AMAZON_PRIME_ENABLED", "true").lower() == "true",
            request_timeout=int(os.environ.get("REQUEST_TIMEOUT", "15")),
            user_agent=os.environ.get(
                "USER_AGENT",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            ),
            log_level=os.environ.get("LOG_LEVEL", "INFO"),
        )
    return _settings
