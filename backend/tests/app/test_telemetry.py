# pylint: disable=missing-module-docstring,missing-function-docstring
import io
import json
import logging
from typing import Iterator

import pytest
from opentelemetry.exporter.otlp.json.file import FileSpanExporter
from opentelemetry.exporter.otlp.json.file._log_exporter import (
    FileLogExporter,
)

from app.settings import GlobalSettings
from app.telemetry import ApiLogs, ApiTraces, TelemetryContext

CHANGED_LOGGER_NAMES = (
    None,
    ApiLogs.LOGGER_NAME,
    *ApiLogs.UVICORN_LOGGER_NAMES,
)


def make_context(**values) -> TelemetryContext:
    return TelemetryContext(GlobalSettings(_env_file=None, **values))


@pytest.fixture(name="log_stream")
def fixture_log_stream() -> Iterator[io.StringIO]:
    """Start the logs on a text stream. Put the loggers back after the
    test.

    The Alembic migrations of other tests turn off the loggers that are
    not in `alembic.ini`. Thus the fixture turns the loggers on."""
    loggers = [logging.getLogger(name) for name in CHANGED_LOGGER_NAMES]
    state = [
        (
            logger,
            logger.handlers[:],
            logger.propagate,
            logger.level,
            logger.disabled,
        )
        for logger in loggers
    ]
    for logger in loggers:
        logger.disabled = False
    stream = io.StringIO()
    ApiLogs(
        make_context(LOG_LEVEL="INFO", ENVIRONMENT="dev"),
        FileLogExporter(stream=stream),
    ).start()
    yield stream
    for logger, handlers, propagate, level, disabled in state:
        logger.handlers[:] = handlers
        logger.propagate = propagate
        logger.setLevel(level)
        logger.disabled = disabled


def log_records(stream: io.StringIO) -> list[dict]:
    """The log records of the stream, one for each line."""
    return [
        json.loads(line)["resourceLogs"][0]["scopeLogs"][0]["logRecords"][0]
        for line in stream.getvalue().splitlines()
    ]


def test_resource_has_service_name_and_environment() -> None:
    attributes = make_context(ENVIRONMENT="dev").resource.attributes

    assert attributes["service.name"] == "eosc-search-service"
    assert attributes["deployment.environment.name"] == "dev"


def test_context_makes_the_resource_one_time() -> None:
    """`Resource.create` makes a new random `service.instance.id` on each
    call. The context must keep one resource for the logs and the traces.
    If not, the log lines and the span lines have different instance IDs."""
    context = make_context()
    resource = context.resource

    assert context.resource is resource


def test_record_is_one_otlp_json_line(log_stream: io.StringIO) -> None:
    logging.getLogger("ess").info("hello %s", "hub")

    (line,) = log_stream.getvalue().splitlines()
    scope_logs = json.loads(line)["resourceLogs"][0]["scopeLogs"][0]
    record = scope_logs["logRecords"][0]
    assert scope_logs["scope"]["name"] == "ess"
    assert record["severityText"] == "INFO"
    assert record["body"] == {"stringValue": "hello hub"}


def test_record_below_the_level_is_not_written(
    log_stream: io.StringIO,
) -> None:
    logging.getLogger("ess").debug("hidden")

    assert log_stream.getvalue() == ""


def test_exception_goes_to_the_attributes(log_stream: io.StringIO) -> None:
    try:
        raise ValueError("boom")
    except ValueError:
        logging.getLogger("ess").exception("failed")

    (record,) = log_records(log_stream)
    keys = {attribute["key"] for attribute in record["attributes"]}
    assert {"exception.type", "exception.stacktrace"} <= keys


def test_uvicorn_records_go_to_the_same_stream(
    log_stream: io.StringIO,
) -> None:
    logging.getLogger("uvicorn.access").warning("GET /")

    (record,) = log_records(log_stream)
    assert record["body"] == {"stringValue": "GET /"}


def test_record_in_a_span_has_the_ids_of_the_trace(
    log_stream: io.StringIO,
) -> None:
    traces = ApiTraces(make_context(), FileSpanExporter(stream=io.StringIO()))
    tracer = traces.provider.get_tracer("test")

    with tracer.start_as_current_span("span") as span:
        logging.getLogger("ess").info("hello")

    (record,) = log_records(log_stream)
    span_context = span.get_span_context()
    assert record["traceId"] == format(span_context.trace_id, "032x")
    assert record["spanId"] == format(span_context.span_id, "016x")


def test_record_out_of_a_span_has_no_trace_id(log_stream: io.StringIO) -> None:
    logging.getLogger("ess").info("hello")

    (record,) = log_records(log_stream)
    assert "traceId" not in record


def test_span_is_one_otlp_json_line() -> None:
    stream = io.StringIO()
    traces = ApiTraces(make_context(), FileSpanExporter(stream=stream))

    with traces.provider.get_tracer("test").start_as_current_span("span"):
        pass

    (line,) = stream.getvalue().splitlines()
    resource_spans = json.loads(line)["resourceSpans"][0]
    assert resource_spans["scopeSpans"][0]["spans"][0]["name"] == "span"
