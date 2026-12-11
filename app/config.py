"""Environment-based configuration. No secrets are committed; see .env.example."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


@dataclass(frozen=True)
class Settings:
    database_url: str
    app_env: str = "development"
    # CORS: space-separated list of allowed origins.
    # Set to "*" only for fully public, read-only endpoints and only in
    # development; never "*" in production with credentialed requests.
    cors_origins: list[str] = field(default_factory=lambda: ["*"])

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


def _parse_origins(raw: str) -> list[str]:
    return [o.strip() for o in raw.split(",") if o.strip()]


def get_settings() -> Settings:
    return Settings(
        database_url=os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg://wiremit:change-me@localhost:5432/wiremit_transfers",
        ),
        app_env=os.getenv("APP_ENV", "development"),
        cors_origins=_parse_origins(os.getenv("CORS_ORIGINS", "*")),
    )
