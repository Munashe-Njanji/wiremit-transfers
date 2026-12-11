"""Business-level metrics for Wiremit.

These are application-defined metrics on top of the automatic HTTP and
SQLAlchemy metrics that OTel instrumentation provides.

Instrument types used
---------------------
Counter     — a value that only goes up (total transfers created, errors).
Histogram   — records individual measurements to track latency distributions.

Label (attribute) rules
-----------------------
GOOD:  transfer.status  ("PENDING", "PAID", "CANCELLED", "FAILED")
GOOD:  error.type       ("InvalidTransferError", "ConflictError")
BAD:   customer_id      (high cardinality — one series per customer)
BAD:   idempotency_key  (sensitive + unbounded cardinality)
BAD:   amount           (use a histogram, not a label)

All instrument calls are wrapped in try/except so a metrics failure never
breaks a business operation.
"""
import logging
import time
from contextlib import contextmanager

logger = logging.getLogger("wiremit.metrics")

_meter = None


def _get_meter():
    global _meter
    if _meter is not None:
        return _meter
    try:
        from opentelemetry import metrics
        _meter = metrics.get_meter("wiremit-transfers")
    except Exception:
        _meter = _NoOpMeter()
    return _meter


# ──────────────────────────────────────────────────── instrument accessors ───
# Each instrument is created lazily on first use so there is no import-time
# dependency on OTel being configured.

_instruments: dict = {}


def _counter(name: str, description: str, unit: str = "1"):
    if name not in _instruments:
        try:
            _instruments[name] = _get_meter().create_counter(
                name, description=description, unit=unit
            )
        except Exception:
            _instruments[name] = _NoOpCounter()
    return _instruments[name]


def _histogram(name: str, description: str, unit: str = "s"):
    if name not in _instruments:
        try:
            _instruments[name] = _get_meter().create_histogram(
                name, description=description, unit=unit
            )
        except Exception:
            _instruments[name] = _NoOpHistogram()
    return _instruments[name]


# ──────────────────────────────────────────────────────── public API ─────────

def record_transfer_created(status: str = "PENDING") -> None:
    """Increment wiremit_transfers_created_total."""
    try:
        _counter(
            "wiremit_transfers_created_total",
            "Total number of transfers created.",
        ).add(1, {"transfer.status": status})
    except Exception:
        pass


def record_transfer_failed(error_type: str) -> None:
    """Increment wiremit_transfers_failed_total with the error classification."""
    try:
        _counter(
            "wiremit_transfers_failed_total",
            "Total number of transfer creation attempts that failed.",
        ).add(1, {"error.type": error_type})
    except Exception:
        pass


def record_transfer_cancelled() -> None:
    try:
        _counter(
            "wiremit_transfers_cancelled_total",
            "Total number of transfers cancelled.",
        ).add(1)
    except Exception:
        pass


@contextmanager
def measure_transfer_duration(operation: str):
    """Context manager that records transfer processing duration.

    Usage::
        with measure_transfer_duration("create"):
            ...
    """
    start = time.perf_counter()
    try:
        yield
    finally:
        elapsed = time.perf_counter() - start
        try:
            _histogram(
                "wiremit_transfer_processing_duration_seconds",
                "Duration of transfer processing operations.",
            ).record(elapsed, {"transfer.operation": operation})
        except Exception:
            pass


# ───────────────────────────────────────────────── no-op fallbacks ───────────

class _NoOpMeter:
    def create_counter(self, *a, **kw): return _NoOpCounter()
    def create_histogram(self, *a, **kw): return _NoOpHistogram()


class _NoOpCounter:
    def add(self, *a, **kw): pass


class _NoOpHistogram:
    def record(self, *a, **kw): pass
