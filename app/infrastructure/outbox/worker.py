"""Transactional outbox worker.

Polls ``outbox_events`` for unprocessed events, dispatches them to registered
handlers, and records the outcome.  Uses ``FOR UPDATE SKIP LOCKED`` so
multiple worker instances can run safely without duplicate processing.

Backoff strategy: exponential with jitter, capped at MAX_BACKOFF_SECONDS.
Maximum attempts: MAX_ATTEMPTS — events that exceed this are marked FAILED
with no next_retry_at, so they don't clog the queue.

Usage (run independently of the FastAPI process):

    python -m app.infrastructure.outbox.worker

The DATABASE_URL environment variable must be set.
"""
import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from random import uniform

logger = logging.getLogger("wiremit.outbox")

_BASE_DELAY_S = 2.0
_MAX_BACKOFF_S = 300.0
_MAX_ATTEMPTS = 5
_POLL_INTERVAL_S = 5.0
_BATCH_SIZE = 10

# Registry of handlers: event_type -> callable(payload: dict) -> None
_HANDLERS: dict[str, list[Callable[[dict], None]]] = {}


def register_handler(event_type: str, handler: Callable[[dict], None]) -> None:
    """Register a callable to be invoked when an event of event_type is processed."""
    _HANDLERS.setdefault(event_type, []).append(handler)


def _backoff(attempt: int) -> datetime:
    delay = min(_BASE_DELAY_S * (2 ** attempt) + uniform(0, 1), _MAX_BACKOFF_S)
    return datetime.now(UTC) + timedelta(seconds=delay)


def _process_once(session_factory) -> int:
    """Fetch and process one batch. Returns the number of events processed."""
    from app.infrastructure.persistence.repositories.sqlalchemy_outbox_repository import (
        SqlAlchemyOutboxRepository,
    )

    processed = 0
    with session_factory() as session:
        repo = SqlAlchemyOutboxRepository(session)
        events = repo.fetch_eligible(batch_size=_BATCH_SIZE)
        now = datetime.now(UTC)
        for event in events:
            repo.mark_processing(event, now)
            session.commit()
            try:
                for handler in _HANDLERS.get(event.event_type, []):
                    handler(event.payload)
                repo.mark_processed(event, datetime.now(UTC))
                session.commit()
                processed += 1
                logger.info(
                    "Outbox event processed: %s [id=%s event_id=%s]",
                    event.event_type, event.id, event.event_id,
                )
            except Exception as exc:
                attempt = event.attempt_count
                error_detail = type(exc).__name__
                next_retry = _backoff(attempt) if attempt < _MAX_ATTEMPTS else None
                repo.mark_failed(event, error_detail, next_retry, datetime.now(UTC))
                session.commit()
                logger.warning(
                    "Outbox event failed: %s [id=%s attempt=%d next_retry=%s]: %s",
                    event.event_type, event.id, attempt + 1, next_retry, error_detail,
                )
    return processed


def run(session_factory, poll_interval: float = _POLL_INTERVAL_S) -> None:
    """Block and poll forever.  Interrupt with Ctrl-C."""
    logger.info("Outbox worker starting (poll_interval=%.1fs)", poll_interval)
    while True:
        try:
            count = _process_once(session_factory)
            if count:
                logger.info("Processed %d outbox event(s)", count)
        except Exception:
            logger.exception("Outbox worker encountered an unexpected error; continuing")
        time.sleep(poll_interval)


if __name__ == "__main__":
    import logging as _logging
    _logging.basicConfig(
        level=_logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    from app.config import get_settings
    from app.infrastructure.persistence.database import make_engine, make_session_factory

    settings = get_settings()
    engine = make_engine(settings.database_url)
    factory = make_session_factory(engine)

    # Register default no-op handlers; replace with real integrations as needed.
    def _log_event(payload: dict) -> None:
        logger.info("Event payload: %s", payload)

    register_handler("transfer.created", _log_event)
    register_handler("transfer.cancelled", _log_event)
    register_handler("transfer.status_changed", _log_event)

    run(factory)
