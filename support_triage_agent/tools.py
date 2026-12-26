"""Typed ADK tools for retrieving synthetic support cases, analyzing sentiment, and saving reports."""

from __future__ import annotations

from typing import Any

from opentelemetry import trace

from support_triage_agent.models import SentimentAssessment
from support_triage_agent.repository import get_repository

_tracer = trace.get_tracer("support_triage_agent.tools")

_NEGATIVE_KEYWORDS: dict[str, tuple[float, str]] = {
    "critical": (-0.35, "Critical severity language"),
    "urgent": (-0.25, "Urgent impact language"),
    "unacceptable": (-0.45, "Explicit dissatisfaction ('unacceptable')"),
    "executive escalation": (-0.40, "Executive escalation requested"),
    "escalate": (-0.30, "Escalation threat mentioned"),
    "engineering leadership": (-0.35, "Leadership involvement demanded"),
    "frustrated": (-0.30, "Customer frustration expressed"),
    "losing transactions": (-0.40, "Direct revenue/transaction impact"),
    "flooded": (-0.25, "Customer-facing outage ripple"),
    "regulatory": (-0.25, "Regulatory deadline at risk"),
    "delayed": (-0.15, "Operational delay reported"),
}

_POSITIVE_KEYWORDS: dict[str, tuple[float, str]] = {
    "thank you": (0.25, "Customer appreciation expressed"),
    "working smoothly": (0.35, "Issue resolved smoothly"),
    "fixed it immediately": (0.35, "Fast resolution acknowledged"),
    "appreciate": (0.20, "Positive feedback on support"),
    "stabilized": (0.15, "Stabilization confirmed"),
}


def list_available_cases(tool_context: Any = None) -> dict[str, Any]:
    """Lists all available synthetic support case numbers in the demo repository.

    Returns:
        A dictionary containing the list of synthetic cases with case_number,
        priority, status, and title.
    """
    with _tracer.start_as_current_span("tool.list_available_cases"):
        cases = get_repository().list_case_numbers()
        return {"status": "ok", "count": len(cases), "cases": cases}


def fetch_support_case(case_number: str, tool_context: Any = None) -> dict[str, Any]:
    """Fetches full metadata, ownership, TAM details, and root cause for a support case.

    Args:
        case_number: Synthetic support case identifier (e.g., 'CASE-2026-001').

    Returns:
        Structured dictionary with full case details or a not_found error listing valid IDs.
    """
    with _tracer.start_as_current_span("tool.fetch_support_case") as span:
        span.set_attribute("case.number", case_number)
        repo = get_repository()
        case = repo.get_case(case_number)
        if case is None:
            return {
                "status": "not_found",
                "error": f"Case '{case_number}' was not found in the synthetic repository.",
                "available_cases": [c["case_number"] for c in repo.list_case_numbers()],
            }

        if tool_context is not None and getattr(tool_context, "state", None) is not None:
            tool_context.state["current_case_number"] = case.case_number
            history = list(tool_context.state.get("recent_cases", []))
            if case.case_number not in history:
                history.append(case.case_number)
                tool_context.state["recent_cases"] = history

        return {"status": "ok", "case": case.model_dump()}


def get_case_timeline(case_number: str, tool_context: Any = None) -> dict[str, Any]:
    """Retrieves the chronological timeline of customer, support, and TAM updates for a case.

    Args:
        case_number: Synthetic support case identifier (e.g., 'CASE-2026-001').

    Returns:
        Dictionary containing the ordered timeline events and actions taken so far.
    """
    with _tracer.start_as_current_span("tool.get_case_timeline") as span:
        span.set_attribute("case.number", case_number)
        case = get_repository().get_case(case_number)
        if case is None:
            return {
                "status": "not_found",
                "error": f"Case '{case_number}' was not found.",
            }
        return {
            "status": "ok",
            "case_number": case.case_number,
            "case_status": case.status,
            "priority": case.priority,
            "actions_taken": case.actions_taken,
            "timeline": [event.model_dump() for event in case.timeline],
        }


def assess_customer_sentiment(case_number: str, tool_context: Any = None) -> dict[str, Any]:
    """Computes a deterministic sentiment and escalation risk assessment from customer messages.

    Args:
        case_number: Synthetic support case identifier (e.g., 'CASE-2026-001').

    Returns:
        Structured SentimentAssessment dictionary with sentiment score, label,
        detected escalation signals, and escalation recommendation.
    """
    with _tracer.start_as_current_span("tool.assess_customer_sentiment") as span:
        span.set_attribute("case.number", case_number)
        case = get_repository().get_case(case_number)
        if case is None:
            return {
                "status": "not_found",
                "error": f"Case '{case_number}' was not found.",
            }

        customer_text = " ".join(
            ev.message.lower() for ev in case.timeline if ev.role == "Customer"
        )
        score = 0.0
        signals: list[str] = []

        for phrase, (weight, label) in _NEGATIVE_KEYWORDS.items():
            if phrase in customer_text:
                score += weight
                signals.append(label)

        for phrase, (weight, label) in _POSITIVE_KEYWORDS.items():
            if phrase in customer_text:
                score += weight
                signals.append(label)

        # Incorporate SLA risk & priority
        if case.sla_breach_risk == "Critical":
            score -= 0.25
            signals.append("Critical SLA breach risk")
        elif case.sla_breach_risk == "High":
            score -= 0.15
            signals.append("High SLA breach risk")

        score = max(-1.0, min(1.0, round(score, 2)))

        if case.status == "Resolved" and score >= 0.0:
            sentiment_label = "Positive"
            escalation_recommended = False
            escalation_urgency = "None"
        elif score <= -0.55 or case.sla_breach_risk == "Critical":
            sentiment_label = "Critical"
            escalation_recommended = True
            escalation_urgency = "Immediate"
        elif score <= -0.25 or case.sla_breach_risk == "High":
            sentiment_label = "Frustrated"
            escalation_recommended = True
            escalation_urgency = "Immediate" if case.priority == "P1" else "Monitor"
        elif score < 0.0:
            sentiment_label = "Concerned"
            escalation_recommended = case.sla_breach_risk in ("High", "Critical")
            escalation_urgency = "Monitor"
        elif score > 0.2:
            sentiment_label = "Positive"
            escalation_recommended = False
            escalation_urgency = "None"
        else:
            sentiment_label = "Neutral"
            escalation_recommended = False
            escalation_urgency = "None"

        assessment = SentimentAssessment(
            case_number=case.case_number,
            sentiment_label=sentiment_label,
            sentiment_score=score,
            escalation_recommended=escalation_recommended,
            escalation_urgency=escalation_urgency,
            signals_detected=signals,
            sla_breach_risk=case.sla_breach_risk,
        )

        if tool_context is not None and getattr(tool_context, "state", None) is not None:
            tool_context.state["last_sentiment"] = assessment.model_dump()

        return {"status": "ok", "assessment": assessment.model_dump()}


def save_triage_report(
    case_number: str,
    summary_markdown: str,
    escalation_needed: bool,
    tool_context: Any = None,
) -> dict[str, Any]:
    """Saves the final structured case triage report to session state for follow-up queries.

    Args:
        case_number: Synthetic support case identifier (e.g., 'CASE-2026-001').
        summary_markdown: The complete 5-section Markdown triage summary.
        escalation_needed: Whether escalation was recommended based on sentiment & SLA risk.

    Returns:
        Confirmation dictionary with saved report count.
    """
    with _tracer.start_as_current_span("tool.save_triage_report") as span:
        span.set_attribute("case.number", case_number)
        span.set_attribute("case.escalation_needed", escalation_needed)

        saved_count = 1
        if tool_context is not None and getattr(tool_context, "state", None) is not None:
            reports = dict(tool_context.state.get("saved_reports", {}))
            reports[case_number.upper()] = {
                "case_number": case_number.upper(),
                "escalation_needed": escalation_needed,
                "summary_markdown": summary_markdown,
            }
            tool_context.state["saved_reports"] = reports
            tool_context.state["current_case_number"] = case_number.upper()
            saved_count = len(reports)

        return {
            "status": "saved",
            "case_number": case_number.upper(),
            "escalation_needed": escalation_needed,
            "total_saved_reports_in_session": saved_count,
        }
