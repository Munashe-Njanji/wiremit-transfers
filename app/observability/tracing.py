"""Convenience helpers for adding custom business spans.

Use these in use cases and service methods to create spans around meaningful
business operations — not around every single function call.

Usage
-----
    from app.observability.tracing import get_tracer, record_exception

    tracer = get_tracer()

    def create_transfer(...):
        with tracer.start_as_current_span("transfer.create") as span:
            span.set_attribute("transfer.customer_id", customer_id)
            span.set_attribute("transfer.amount_usd", str(amount.amount))
            ...

Rules
-----
- Never put idempotency keys, emails, account references or full amounts
  formatted as label values on spans.  Amounts are acceptable as numeric
  attributes for debugging latency by value range.
- Keep span names short and operation-oriented: "transfer.create",
  "transfer.cancel", "fee.calculate".
- Record exceptions on spans so they appear as error events in the trace.
"""
import logging

logger = logging.getLogger("wiremit.tracing")

_SERVICE_NAME = "wiremit-transfers"


def get_tracer():
    """Return the global OTel tracer.

    Returns a no-op tracer when OTel is not configured — all ``with tracer``
    blocks still execute normally, they just don't produce spans.
    """
    try:
        from opentelemetry import trace
        return trace.get_tracer(_SERVICE_NAME)
    except Exception:
        return _NoOpTracer()


def record_exception(span, exc: Exception, *, reraise: bool = True) -> None:
    """Record an exception on a span and optionally re-raise it."""
    try:
        from opentelemetry.trace import StatusCode
        span.record_exception(exc)
        span.set_status(StatusCode.ERROR, type(exc).__name__)
    except Exception:
        pass
    if reraise:
        raise exc


def current_trace_id() -> str:
    """Return the current trace ID as a hex string, or empty string if none."""
    try:
        from opentelemetry import trace
        ctx = trace.get_current_span().get_span_context()
        if ctx and ctx.trace_id:
            return format(ctx.trace_id, "032x")
    except Exception:
        pass
    return ""


# ─────────────────────────────────────────────── no-op fallback for tests ───

class _NoOpSpan:
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def set_attribute(self, *a): pass
    def record_exception(self, *a): pass
    def set_status(self, *a): pass
    def add_event(self, *a): pass


class _NoOpTracer:
    def start_as_current_span(self, *a, **kw):
        return _NoOpSpan()
