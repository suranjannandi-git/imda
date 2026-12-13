"""Guarded OpenTelemetry setup: additive, never blocks startup."""

from __future__ import annotations

from fastapi import FastAPI

from app.config import Settings
from app.middleware.request_logging import logger


def setup_tracing(app: FastAPI, settings: Settings) -> bool:
    """Instrument the app when an OTLP endpoint is configured. Returns True when tracing is active."""
    if not settings.otel_exporter_otlp_endpoint:
        return False
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        provider = TracerProvider(resource=Resource.create({"service.name": "vendor-onboarding-portal"}))
        provider.add_span_processor(
            BatchSpanProcessor(OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint))
        )
        trace.set_tracer_provider(provider)
        FastAPIInstrumentor.instrument_app(app)
        return True
    except Exception as exc:  # noqa: BLE001 - tracing must never block the app
        logger.warning("tracing_disabled", error_type=type(exc).__name__)
        return False
