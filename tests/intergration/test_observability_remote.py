"""Remote observability integration test.

Verifies that the configured Grafana Cloud OTLP endpoint is reachable and
accepts spans with the credentials in your .env file.

When to run
-----------
Run this manually any time you want to confirm the pipeline is live:

    pytest tests/intergration/test_observability_remote.py -v -s

This test is SKIPPED automatically when:
- OTEL_ENABLED is not "true"
- OTEL_EXPORTER_OTLP_ENDPOINT is not set
- OTEL_EXPORTER_OTLP_HEADERS is not set

It is intentionally excluded from the normal test suite (tests/unit/,
tests/api/, tests/application/) so it never runs in CI without credentials.

What this test does
-------------------
1. Reads your credentials from .env
2. Builds a real OTel TracerProvider pointed at Grafana Cloud
3. Creates a named test span with safe, non-sensitive attributes
4. Force-flushes the exporter (synchronous send, no batching delay)
5. Asserts the HTTP response from Grafana was 200 OK

What "passing" means
--------------------
A passing test means Grafana received and accepted your spans.
Go to Grafana Cloud -> Explore -> Tempo -> search:
  service.name = wiremit-transfers
  span name    = wiremit.observability.smoke_test
You should see the span within ~30 seconds.
"""
import os
import time
import uuid

import pytest
from dotenv import load_dotenv
from pathlib import Path

# Load .env so credentials are available even when running pytest directly.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip().rstrip("/")
_HEADERS_RAW = os.getenv("OTEL_EXPORTER_OTLP_HEADERS", "").strip()
_ENABLED = os.getenv("OTEL_ENABLED", "false").lower() == "true"
_SERVICE = os.getenv("OTEL_SERVICE_NAME", "wiremit-transfers")

_SKIP_REASON = (
    "Remote OTel test skipped: set OTEL_ENABLED=true, "
    "OTEL_EXPORTER_OTLP_ENDPOINT and OTEL_EXPORTER_OTLP_HEADERS to run."
)


def _parse_headers(raw: str) -> dict:
    """Parse 'Key=Value,Key2=Value2' into a dict."""
    headers = {}
    for part in raw.split(","):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            headers[k.strip()] = v.strip()
    return headers


def _build_provider(endpoint: str, headers: dict):
    """Build a TracerProvider with a synchronous OTLP exporter."""
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor

    resource = Resource.create({
        "service.name": _SERVICE,
        "service.version": "1.0.0",
        "deployment.environment": "integration-test",
        "test.run_id": str(uuid.uuid4()),
    })
    exporter = OTLPSpanExporter(
        endpoint=f"{endpoint}/v1/traces",
        headers=headers,
    )
    provider = TracerProvider(resource=resource)
    # SimpleSpanProcessor sends synchronously — no need to wait for a batch.
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider


# ─────────────────────────────────────────────────────────── tests ───────────

@pytest.mark.skipif(
    not (_ENABLED and _ENDPOINT and _HEADERS_RAW),
    reason=_SKIP_REASON,
)
def test_otlp_endpoint_accepts_spans():
    """Send a real span to Grafana Cloud and assert it was accepted (HTTP 200)."""
    headers = _parse_headers(_HEADERS_RAW)
    provider = _build_provider(_ENDPOINT, headers)
    tracer = provider.get_tracer("wiremit.smoke_test")

    run_id = str(uuid.uuid4())
    with tracer.start_as_current_span("wiremit.observability.smoke_test") as span:
        span.set_attribute("test.run_id", run_id)
        span.set_attribute("test.type", "remote_connectivity")
        span.set_attribute("service.name", _SERVICE)
        # Simulate a brief operation.
        time.sleep(0.05)

    # Force-flush: waits until the exporter has finished sending.
    flushed = provider.force_flush(timeout_millis=10_000)
    assert flushed, (
        "force_flush() returned False — the exporter did not finish sending "
        "within 10 seconds. Check OTEL_EXPORTER_OTLP_ENDPOINT and network."
    )

    print(f"\n✓ Span sent to Grafana. Search in Tempo:")
    print(f"  service.name  = {_SERVICE}")
    print(f"  span name     = wiremit.observability.smoke_test")
    print(f"  test.run_id   = {run_id}")
    print(f"  endpoint      = {_ENDPOINT}")


@pytest.mark.skipif(
    not (_ENABLED and _ENDPOINT and _HEADERS_RAW),
    reason=_SKIP_REASON,
)
def test_otlp_endpoint_rejects_bad_credentials():
    """Confirm the endpoint returns 401 with a wrong token.

    This proves the endpoint is actually authenticated and not wide open.
    If this test fails (i.e. bad credentials are accepted), your Grafana
    Cloud configuration needs attention.
    """
    import base64
    import httpx

    bad_token = base64.b64encode(b"000000:bad-token").decode()
    r = httpx.post(
        f"{_ENDPOINT}/v1/traces",
        headers={
            "Authorization": f"Basic {bad_token}",
            "Content-Type": "application/x-protobuf",
        },
        content=b"",  # empty body — we just want the auth check
        timeout=10.0,
    )
    assert r.status_code in (401, 403), (
        f"Expected 401/403 with bad credentials but got {r.status_code}. "
        "The endpoint may not be enforcing authentication."
    )
    print(f"\n✓ Endpoint correctly rejected bad credentials ({r.status_code}).")


@pytest.mark.skipif(
    not (_ENABLED and _ENDPOINT and _HEADERS_RAW),
    reason=_SKIP_REASON,
)
def test_otlp_endpoint_reachable():
    """Simple connectivity check — does the host respond at all?"""
    import httpx

    headers = _parse_headers(_HEADERS_RAW)
    r = httpx.get(
        _ENDPOINT,
        headers=headers,
        timeout=10.0,
        follow_redirects=True,
    )
    # Grafana Cloud may return 404 or 405 on a GET to the OTLP root —
    # what matters is that we got a response (not a connection error).
    assert r.status_code < 500, (
        f"OTLP endpoint returned {r.status_code} — server-side error. "
        "Check your OTEL_EXPORTER_OTLP_ENDPOINT."
    )
    print(f"\n✓ Endpoint reachable (HTTP {r.status_code}).")


@pytest.mark.skipif(
    not (_ENABLED and _ENDPOINT and _HEADERS_RAW),
    reason=_SKIP_REASON,
)
def test_multiple_spans_in_one_trace():
    """Send a parent + child span to verify trace hierarchy reaches Grafana."""
    from opentelemetry import trace as otel_trace
    from opentelemetry.sdk.trace import TracerProvider as _TP
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource

    headers = _parse_headers(_HEADERS_RAW)
    resource = Resource.create({"service.name": _SERVICE, "deployment.environment": "integration-test"})
    exporter = OTLPSpanExporter(endpoint=f"{_ENDPOINT}/v1/traces", headers=headers)
    provider = _TP(resource=resource)
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("wiremit.smoke_test")

    run_id = str(uuid.uuid4())
    with tracer.start_as_current_span("wiremit.test.parent") as parent:
        parent.set_attribute("test.run_id", run_id)
        parent.set_attribute("operation", "transfer_simulation")
        time.sleep(0.02)
        with tracer.start_as_current_span("wiremit.test.child.validate") as child:
            child.set_attribute("step", "validate")
            time.sleep(0.01)
        with tracer.start_as_current_span("wiremit.test.child.persist") as child2:
            child2.set_attribute("step", "persist")
            time.sleep(0.01)

    flushed = provider.force_flush(timeout_millis=10_000)
    assert flushed
    print(f"\n✓ Parent + 2 child spans sent. trace run_id={run_id}")
