# pylint: disable=too-few-public-methods
"""Telemetry of the hub: logs and traces as OTLP JSON Lines (OpenTelemetry)"""

import logging
from functools import cached_property

from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import (
    LogRecordExporter,
    SimpleLogRecordProcessor,
)
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter

from app.settings import GlobalSettings, settings


class TelemetryContext:
    """The telemetry values that the settings give."""

    SERVICE_NAME = "eosc-search-service"

    def __init__(self, app_settings: GlobalSettings):
        self._settings = app_settings

    @property
    def log_level(self) -> str:
        """The level of the logger of the hub."""
        return self._settings.LOG_LEVEL

    @cached_property
    def resource(self) -> Resource:
        """The resource that the logs and the traces share. The variable
        OTEL_RESOURCE_ATTRIBUTES adds more attributes."""
        return Resource.create(
            {
                "service.name": self.SERVICE_NAME,
                "deployment.environment.name": self._settings.ENVIRONMENT,
            }
        )


class ApiLogs:
    """Logs of the API process."""

    LOGGER_NAME = "ess"
    UVICORN_LOGGER_NAMES = ("uvicorn", "uvicorn.error", "uvicorn.access")

    def __init__(self, context: TelemetryContext, exporter: LogRecordExporter):
        self._context = context
        self._exporter = exporter

    def start(self) -> None:
        """Send the records of the `logging` module to the exporter. Each
        record is one line. A record in a span has the IDs of the trace and
        of the span."""
        provider = LoggerProvider(resource=self._context.resource)
        provider.add_log_record_processor(
            SimpleLogRecordProcessor(self._exporter)
        )
        logging.getLogger().addHandler(
            LoggingHandler(logger_provider=provider)
        )
        logging.getLogger(self.LOGGER_NAME).setLevel(self._context.log_level)
        for name in self.UVICORN_LOGGER_NAMES:
            self._send_to_root(logging.getLogger(name))

    @staticmethod
    def _send_to_root(logger: logging.Logger) -> None:
        """Uvicorn gives its loggers text handlers. Remove the handlers,
        then the root handler gets the records."""
        logger.handlers.clear()
        logger.propagate = True


class ApiTraces:
    """Traces of the API process."""

    def __init__(self, context: TelemetryContext, exporter: SpanExporter):
        self._provider = TracerProvider(resource=context.resource)
        self._provider.add_span_processor(SimpleSpanProcessor(exporter))

    @property
    def provider(self) -> TracerProvider:
        """The provider that FastAPI uses for the request spans. Each span
        is one line of the exporter."""
        return self._provider

    def start(self) -> None:
        """Send the trace context with each request of an `httpx`
        client."""
        HTTPXClientInstrumentor().instrument(tracer_provider=self._provider)


telemetry_context = TelemetryContext(settings)
