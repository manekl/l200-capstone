"""Unit tests for synthetic repository and ADK support case triage tools."""

from __future__ import annotations

import types
import unittest

from support_triage_agent.tools import (
    assess_customer_sentiment,
    fetch_support_case,
    get_case_timeline,
    list_available_cases,
    save_triage_report,
)


def _fake_tool_context() -> types.SimpleNamespace:
    return types.SimpleNamespace(state={})


class TestSupportTriageTools(unittest.TestCase):
    def test_list_available_cases_returns_synthetic_cases(self) -> None:
        result = list_available_cases()
        self.assertEqual(result["status"], "ok")
        self.assertGreaterEqual(result["count"], 4)
        case_ids = {c["case_number"] for c in result["cases"]}
        self.assertIn("CASE-2026-001", case_ids)
        self.assertIn("CASE-2026-003", case_ids)

    def test_fetch_support_case_updates_session_state(self) -> None:
        ctx = _fake_tool_context()
        result = fetch_support_case("CASE-2026-001", tool_context=ctx)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["case"]["priority"], "P1")
        self.assertTrue(result["case"]["tam"]["involved"])
        self.assertEqual(ctx.state["current_case_number"], "CASE-2026-001")
        self.assertEqual(ctx.state["recent_cases"], ["CASE-2026-001"])

    def test_fetch_support_case_not_found(self) -> None:
        result = fetch_support_case("CASE-2026-999")
        self.assertEqual(result["status"], "not_found")
        self.assertIn("CASE-2026-001", result["available_cases"])

    def test_get_case_timeline(self) -> None:
        result = get_case_timeline("CASE-2026-002")
        self.assertEqual(result["status"], "ok")
        self.assertGreaterEqual(len(result["timeline"]), 3)
        self.assertGreaterEqual(len(result["actions_taken"]), 2)

    def test_sentiment_critical_escalation_for_p1_outage(self) -> None:
        ctx = _fake_tool_context()
        result = assess_customer_sentiment("CASE-2026-004", tool_context=ctx)
        self.assertEqual(result["status"], "ok")
        assessment = result["assessment"]
        self.assertEqual(assessment["sentiment_label"], "Critical")
        self.assertTrue(assessment["escalation_recommended"])
        self.assertEqual(assessment["escalation_urgency"], "Immediate")
        self.assertIn("last_sentiment", ctx.state)

    def test_sentiment_positive_no_escalation_for_resolved_case(self) -> None:
        result = assess_customer_sentiment("CASE-2026-003")
        self.assertEqual(result["status"], "ok")
        assessment = result["assessment"]
        self.assertEqual(assessment["sentiment_label"], "Positive")
        self.assertFalse(assessment["escalation_recommended"])
        self.assertEqual(assessment["escalation_urgency"], "None")

    def test_save_triage_report_persists_in_session_state(self) -> None:
        ctx = _fake_tool_context()
        res = save_triage_report(
            case_number="CASE-2026-001",
            summary_markdown="## 1. TLDR\nQuota exhaustion in us-central1.",
            escalation_needed=True,
            tool_context=ctx,
        )
        self.assertEqual(res["status"], "saved")
        self.assertEqual(res["total_saved_reports_in_session"], 1)
        self.assertIn("CASE-2026-001", ctx.state["saved_reports"])


if __name__ == "__main__":
    unittest.main()
