"""Environment-based configuration. No secrets are committed; see .env.example."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


@dataclass(frozen=True)
class Settings:
    database_url: str
    app_env: str = "development"

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


def get_settings() -> Settings:
    return Settings(
        database_url=os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg://wiremit:change-me@localhost:5432/wiremit_transfers",
        ),
        app_env=os.getenv("APP_ENV", "development"),
    )
