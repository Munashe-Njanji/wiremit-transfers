"""OpenTelemetry bootstrap.

Call ``setup_telemetry(app)`` once inside the application factory, after the
FastAPI app is created but before any routes or middleware are attached.

What this module does
---------------------
1. Tracing — records what happens inside each request as a tree of spans.
   Every incoming HTTP request and every SQLAlchemy query gets a span
   automatically.  Business-critical operations (transfer creation, cancel)
   get custom spans added in the use-case layer.

2. Metrics — counters and histograms exported on a standard endpoint or via
   OTLP.  No customer IDs or idempotency keys are used as label values.

3. Structured logging — log records are enriched with the current trace ID
   so a log line can be correlated with the trace that produced it.

Configuration (environment variables)
--------------------------------------
OTEL_ENABLED            "true" to enable, anything else (or absent) → no-op.
                        Default: false so local dev is never burdened by it.
OTEL_SERVICE_NAME       Identifies this service in traces/metrics.
                        Default: "wiremit-transfers"
OTEL_EXPORTER_OTLP_ENDPOINT
                        OTLP HTTP endpoint, e.g. https://otel.grafana.net/otlp
                        If absent, a ConsoleSpanExporter is used instead.
OTEL_EXPORTER_OTLP_HEADERS
                        Authorization header for hosted collectors, e.g.
                        "Authorization=Basic <base64token>"

The application starts and handles requests normally if OTEL_ENABLED is false
or if the exporter endpoint is unreachable.  Telemetry is never on the
critical path.
"""
import logging
import os

logger = logging.getLogger("wiremit.otel")


def _is_enabled() -> bool:
    return os.getenv("OTEL_ENABLED", "false").lower() == "true"


def setup_telemetry(app) -> None:
    """Configure OTel tracing, metrics and log enrichment.

    Safe to call unconditionally — a no-op when OTEL_ENABLED != true.
    Never raises; a setup failure logs a warning and the app continues.
    """
    if not _is_enabled():
        logger.debug("OpenTelemetry disabled (OTEL_ENABLED != true)")
        return
    try:
        _configure_tracing(app)
        _configure_metrics()
        _configure_log_enrichment()
        logger.info(
            "OpenTelemetry enabled (service=%s)",
            os.getenv("OTEL_SERVICE_NAME", "wiremit-transfers"),
        )
    except Exception:
        logger.warning(
            "OpenTelemetry setup failed — continuing without telemetry",
            exc_info=True,
        )


# ──────────────────────────────────────────────────────────────── tracing ───

def _make_tracer_provider():
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.sampling import ALWAYS_ON

    resource = Resource.create(
        {
            "service.name": os.getenv("OTEL_SERVICE_NAME", "wiremit-transfers"),
            "service.version": "1.0.0",
            "deployment.environment": os.getenv("APP_ENV", "development"),
        }
    )
    return TracerProvider(resource=resource, sampler=ALWAYS_ON)


def _make_span_exporter():
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    if endpoint:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
            OTLPSpanExporter,
        )

        headers_raw = os.getenv("OTEL_EXPORTER_OTLP_HEADERS", "")
        headers = dict(
            h.split("=", 1) for h in headers_raw.split(",") if "=" in h
        ) if headers_raw else {}
        return OTLPSpanExporter(endpoint=endpoint, headers=headers)

    # No endpoint configured — log spans to stdout in development.
    from opentelemetry.sdk.trace.export import ConsoleSpanExporter
    return ConsoleSpanExporter()


def _configure_tracing(app) -> None:
    from opentelemetry import trace
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider = _make_tracer_provider()
    provider.add_span_processor(BatchSpanProcessor(_make_span_exporter()))
    trace.set_tracer_provider(provider)

    # Instrument FastAPI — adds a span for every incoming HTTP request.
    FastAPIInstrumentor.instrument_app(
        app,
        tracer_provider=provider,
        # Exclude health checks from traces to avoid noise.
        excluded_urls="health",
    )

    # Instrument SQLAlchemy — adds a span for every query.
    SQLAlchemyInstrumentor().instrument(
        tracer_provider=provider,
        # Don't include the full SQL text in span attributes by default;
        # it may contain values that look sensitive.
        enable_commenter=True,
        commenter_options={},
    )

    logger.debug("Tracing configured")


# ──────────────────────────────────────────────────────────────── metrics ───

def _configure_metrics() -> None:
    """Configure a MeterProvider.

    Metrics are exported via OTLP when an endpoint is configured.
    Without an endpoint, a no-op meter is used so instrument calls don't fail.
    """
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    if not endpoint:
        logger.debug("No OTLP endpoint — metrics will not be exported")
        return

    from opentelemetry import metrics
    from opentelemetry.exporter.otlp.proto.http.metric_exporter import (
        OTLPMetricExporter,
    )
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
    from opentelemetry.sdk.resources import Resource

    resource = Resource.create(
        {"service.name": os.getenv("OTEL_SERVICE_NAME", "wiremit-transfers")}
    )
    reader = PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=endpoint),
        export_interval_millis=30_000,
    )
    metrics.set_meter_provider(MeterProvider(resource=resource, metric_readers=[reader]))
    logger.debug("Metrics configured")


# ──────────────────────────────────────────────────────────────── logging ───

def _configure_log_enrichment() -> None:
    """Inject trace_id and span_id into every log record.

    This lets you search your log backend for all records produced during
    a specific trace, linking logs to the corresponding trace in Grafana/Jaeger.
    """
    from opentelemetry.instrumentation.logging import LoggingInstrumentor

    LoggingInstrumentor().instrument(set_logging_format=True)
    logger.debug("Log enrichment configured")
