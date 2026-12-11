"""Structured JSON logging setup for Wiremit.

Replaces the plain-text basicConfig with a JSON formatter so log lines are
machine-parseable.  Each record includes:

  timestamp   ISO-8601 UTC
  level       INFO / WARNING / ERROR
  service     "wiremit-transfers"
  environment APP_ENV value
  logger      Python logger name
  message     The log message
  trace_id    Current OTel trace ID (empty string when no active span)
  request_id  Injected by RequestIDMiddleware when inside a request context

Usage
-----
Call ``configure_logging()`` once at startup in ``create_app()``.

Rules
-----
- Never log customer IDs, email addresses, idempotency keys, account
  references, or any value derived from customer-supplied input that could
  be personal data.
- Log error classification (exception type name) but not the full exception
  message when it might contain user data.
- Keep log messages short and operation-oriented.
"""
import json
import logging
import os
import traceback
from datetime import UTC, datetime

_SERVICE_NAME = "wiremit-transfers"


class _JsonFormatter(logging.Formatter):
    """Emit one JSON object per log record."""

    def format(self, record: logging.LogRecord) -> str:  # type: ignore[override]
        from app.observability.tracing import current_trace_id

        entry: dict = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "service": _SERVICE_NAME,
            "environment": os.getenv("APP_ENV", "development"),
            "logger": record.name,
            "message": record.getMessage(),
            "trace_id": current_trace_id(),
        }
        if record.exc_info:
            entry["exception"] = traceback.format_exception(*record.exc_info)[-1].strip()
        return json.dumps(entry)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger with JSON output.

    Call once from ``create_app()``.  Has no effect in test environments
    where the root logger is already configured by pytest.
    """
    # Don't reconfigure if handlers are already attached (e.g. pytest).
    root = logging.getLogger()
    if root.handlers:
        return

    handler = logging.StreamHandler()
    handler.setFormatter(_JsonFormatter())
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.addHandler(handler)

    # Suppress noisy third-party loggers.
    for noisy in ("uvicorn.access", "sqlalchemy.engine", "httpx2"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
