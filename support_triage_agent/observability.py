"""Observability, OpenTelemetry tracing, and ADK guardrail callbacks."""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
    SimpleSpanProcessor,
)

from support_triage_agent.config import settings

logger = logging.getLogger("support_triage_agent")

CASE_NUMBER_RE = re.compile(r"^CASE-\d{4}-\d{3,6}$", re.IGNORECASE)
PII_OR_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("api_key", re.compile(r"AIza[0-9A-Za-z\-_]{35}")),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("credit_card", re.compile(r"\b(?:\d[ -]*?){13,16}\b")),
)

_TELEMETRY_INITIALIZED = False


def setup_telemetry() -> trace.Tracer:
    """Initializes OpenTelemetry tracing (Cloud Trace in GCP or local structured logging)."""
    global _TELEMETRY_INITIALIZED
    if not _TELEMETRY_INITIALIZED:
        logging.basicConfig(
            level=getattr(logging, settings.log_level.upper(), logging.INFO),
            format="%(message)s",
        )
        resource = Resource.create({"service.name": "cloud-support-triage-agent"})
        provider = TracerProvider(resource=resource)

        if settings.enable_cloud_trace:
            try:
                from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter

                provider.add_span_processor(BatchSpanProcessor(CloudTraceSpanExporter()))
            except Exception as exc:  # pragma: no cover - optional GCP dependency
                log_event("cloud_trace_init_fallback", level="WARNING", error=str(exc))
                provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
        trace.set_tracer_provider(provider)
        _TELEMETRY_INITIALIZED = True
    return trace.get_tracer("support_triage_agent")


def log_event(event: str, level: str = "INFO", **fields: Any) -> None:
    """Emits a structured JSON log line suitable for Cloud Logging."""
    payload = {"event": event, "timestamp": time.time(), **fields}
    log_fn = getattr(logger, level.lower(), logger.info)
    log_fn(json.dumps(payload, default=str))


def before_agent_callback(callback_context: Any) -> None:
    """Records agent start timestamp in state for latency telemetry."""
    agent_name = getattr(callback_context, "agent_name", "unknown_agent")
    state = getattr(callback_context, "state", None)
    if state is not None:
        state[f"_start_ts_{agent_name}"] = time.perf_counter()
    log_event("agent_start", agent=agent_name)
    return None


def after_agent_callback(callback_context: Any) -> None:
    """Emits agent completion latency telemetry."""
    agent_name = getattr(callback_context, "agent_name", "unknown_agent")
    state = getattr(callback_context, "state", None)
    duration_ms: float | None = None
    if state is not None:
        start_ts = state.get(f"_start_ts_{agent_name}")
        if isinstance(start_ts, (int, float)):
            duration_ms = round((time.perf_counter() - start_ts) * 1000, 2)
    log_event("agent_end", agent=agent_name, duration_ms=duration_ms)
    return None


def before_tool_callback(
    tool: Any,
    args: dict[str, Any],
    tool_context: Any,
) -> dict[str, Any] | None:
    """Guardrail callback validating case IDs and blocking PII/secrets in tool arguments."""
    tool_name = getattr(tool, "name", str(tool))
    state = getattr(tool_context, "state", None)
    if state is not None:
        state[f"_tool_start_{tool_name}"] = time.perf_counter()

    # Validate case_number format when provided
    if "case_number" in args and isinstance(args["case_number"], str):
        candidate = args["case_number"].strip()
        if not CASE_NUMBER_RE.match(candidate):
            log_event(
                "tool_guardrail_blocked",
                level="WARNING",
                tool=tool_name,
                reason="invalid_case_number_format",
                case_number=candidate,
            )
            return {
                "status": "invalid_input",
                "error": (
                    f"Case number '{candidate}' does not match expected synthetic format "
                    "'CASE-YYYY-NNN' (for example, CASE-2026-001). "
                    "Call list_available_cases to see available demo cases."
                ),
            }

    # Block accidental PII or API keys in persisted summaries
    for arg_key, arg_val in args.items():
        if isinstance(arg_val, str):
            for pattern_name, pattern in PII_OR_SECRET_PATTERNS:
                if pattern.search(arg_val):
                    log_event(
                        "tool_guardrail_blocked",
                        level="WARNING",
                        tool=tool_name,
                        reason=f"sensitive_pattern_{pattern_name}",
                        arg_key=arg_key,
                    )
                    return {
                        "status": "blocked_by_guardrail",
                        "error": (
                            f"Tool call blocked: detected potential sensitive pattern "
                            f"({pattern_name}) in '{arg_key}'. Redact before retrying."
                        ),
                    }

    log_event("tool_start", tool=tool_name, arg_keys=sorted(args.keys()))
    return None


def after_tool_callback(
    tool: Any,
    args: dict[str, Any],
    tool_context: Any,
    tool_response: dict[str, Any],
) -> dict[str, Any] | None:
    """Logs structured tool completion telemetry and duration."""
    tool_name = getattr(tool, "name", str(tool))
    state = getattr(tool_context, "state", None)
    duration_ms: float | None = None
    if state is not None:
        start_ts = state.get(f"_tool_start_{tool_name}")
        if isinstance(start_ts, (int, float)):
            duration_ms = round((time.perf_counter() - start_ts) * 1000, 2)
    status = tool_response.get("status", "ok") if isinstance(tool_response, dict) else "ok"
    log_event(
        "tool_end",
        tool=tool_name,
        status=status,
        duration_ms=duration_ms,
        case_number=args.get("case_number"),
    )
    return None
