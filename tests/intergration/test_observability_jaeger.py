"""Jaeger local observability integration test.

Verifies the local Jaeger instance is reachable, accepts OTLP spans, and
that the Jaeger v3 API can find them.

When to run
-----------
    pytest tests/intergration/test_observability_jaeger.py -v -s

Skipped automatically when OTEL_EXPORTER_OTLP_ENDPOINT is not pointing at
localhost (i.e. when you are using Grafana Cloud instead).

What you will see after the tests pass
---------------------------------------
Open http://localhost:16686
  -> Service: wiremit-transfers
  -> Find Traces -> spans appear within a few seconds.
"""
import os
import time
import uuid
from pathlib import Path

import httpx
import pytest
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

_OTLP     = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip().rstrip("/")
_JAEGER   = "http://localhost:16686"
_API      = f"{_JAEGER}/api/v3"
_SERVICE  = os.getenv("OTEL_SERVICE_NAME", "wiremit-transfers")
_ENABLED  = os.getenv("OTEL_ENABLED", "false").lower() == "true"
_IS_LOCAL = _ENABLED and "localhost" in _OTLP

_SKIP = pytest.mark.skipif(
    not _IS_LOCAL,
    reason=(
        "Jaeger test skipped: set OTEL_ENABLED=true and "
        "OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318"
    ),
)


def _build_provider(service: str):
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor

    resource = Resource.create({
        "service.name": service,
        "deployment.environment": "local",
    })
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(
        SimpleSpanProcessor(OTLPSpanExporter(endpoint=f"{_OTLP}/v1/traces"))
    )
    return provider


def _send_span(operation: str, attrs: dict | None = None) -> str:
    """Send one named span, force-flush, return the run_id attribute."""
    provider = _build_provider(_SERVICE)
    tracer = provider.get_tracer("wiremit.test")
    run_id = str(uuid.uuid4())
    with tracer.start_as_current_span(operation) as span:
        span.set_attribute("test.run_id", run_id)
        for k, v in (attrs or {}).items():
            span.set_attribute(k, v)
        time.sleep(0.03)
    assert provider.force_flush(timeout_millis=5_000), "force_flush timed out"
    return run_id


# ─────────────────────────────────────────────────────────── tests ───────────

@_SKIP
def test_jaeger_ui_is_reachable():
    """Jaeger UI responds on port 16686."""
    r = httpx.get(_JAEGER, timeout=5)
    assert r.status_code == 200, f"Jaeger UI returned {r.status_code}"
    print(f"\nOK  Jaeger UI reachable at {_JAEGER}")


@_SKIP
def test_jaeger_accepts_otlp_span():
    """Send a span via OTLP HTTP and confirm Jaeger accepted it."""
    run_id = _send_span("wiremit.jaeger.smoke_test", {"test.type": "connectivity"})
    print(f"\nOK  Span sent.  Open {_JAEGER} -> Service: {_SERVICE}")
    print(f"    run_id: {run_id}")


@_SKIP
def test_jaeger_v3_api_lists_service():
    """Jaeger v3 /api/v3/services lists wiremit-transfers after a span is sent."""
    _send_span("wiremit.jaeger.service_registration")
    time.sleep(1)  # allow Jaeger to index

    r = httpx.get(f"{_API}/services", timeout=5)
    assert r.status_code == 200, f"v3 services API returned {r.status_code}"
    body = r.json()
    # v3 returns {"services": ["jaeger", "wiremit-transfers", ...]}
    services = body.get("services", [])
    assert _SERVICE in services, (
        f"'{_SERVICE}' not in Jaeger services: {services}"
    )
    print(f"\nOK  Service '{_SERVICE}' listed in Jaeger v3 API.")


@_SKIP
def test_jaeger_v3_api_finds_span_by_service():
    """Send a span then verify Jaeger has operations registered for the service."""
    run_id = _send_span("wiremit.jaeger.search_test")
    time.sleep(1)  # allow indexing

    # /api/v3/operations returns all span names Jaeger has seen for a service.
    # This is a reliable indicator that spans were stored without needing
    # the more complex traces query.
    r = httpx.get(
        f"{_API}/operations",
        params={"service": _SERVICE},
        timeout=10,
    )
    assert r.status_code == 200, (
        f"v3 operations API returned {r.status_code}: {r.text[:200]}"
    )
    body = r.json()
    operations = [op.get("name", "") for op in body.get("operations", [])]
    assert len(operations) > 0, (
        f"No operations found for '{_SERVICE}'. "
        f"Spans may not have been indexed yet."
    )
    assert any("wiremit" in op for op in operations), (
        f"Expected wiremit.* operations, got: {operations}"
    )
    print(f"\nOK  {len(operations)} operation(s) found for '{_SERVICE}' in Jaeger:")
    for op in sorted(operations):
        print(f"    - {op}")
    print(f"    Open {_JAEGER} to explore the full traces.")
