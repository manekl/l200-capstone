"""Unit tests for guardrail callbacks and observability hooks."""

from __future__ import annotations

import types
import unittest

from support_triage_agent.observability import (
    after_agent_callback,
    after_tool_callback,
    before_agent_callback,
    before_tool_callback,
)


class TestObservabilityAndGuardrails(unittest.TestCase):
    def test_before_tool_allows_valid_case_number(self) -> None:
        tool = types.SimpleNamespace(name="fetch_support_case")
        ctx = types.SimpleNamespace(state={})
        verdict = before_tool_callback(tool, {"case_number": "CASE-2026-001"}, ctx)
        self.assertIsNone(verdict)
        self.assertIn("_tool_start_fetch_support_case", ctx.state)

    def test_before_tool_blocks_malformed_case_number(self) -> None:
        tool = types.SimpleNamespace(name="fetch_support_case")
        ctx = types.SimpleNamespace(state={})
        verdict = before_tool_callback(tool, {"case_number": "DROP TABLE cases;"}, ctx)
        self.assertIsNotNone(verdict)
        self.assertEqual(verdict["status"], "invalid_input")

    def test_before_tool_blocks_sensitive_pattern(self) -> None:
        tool = types.SimpleNamespace(name="save_triage_report")
        ctx = types.SimpleNamespace(state={})
        verdict = before_tool_callback(
            tool,
            {
                "case_number": "CASE-2026-001",
                "summary_markdown": "Customer SSN 123-45-6789 leaked",
                "escalation_needed": True,
            },
            ctx,
        )
        self.assertIsNotNone(verdict)
        self.assertEqual(verdict["status"], "blocked_by_guardrail")

    def test_agent_and_tool_lifecycle_callbacks_do_not_raise(self) -> None:
        agent_ctx = types.SimpleNamespace(agent_name="technical_investigator_agent", state={})
        self.assertIsNone(before_agent_callback(agent_ctx))
        self.assertIsNone(after_agent_callback(agent_ctx))

        tool = types.SimpleNamespace(name="fetch_support_case")
        tool_ctx = types.SimpleNamespace(state={"_tool_start_fetch_support_case": 0.0})
        self.assertIsNone(
            after_tool_callback(tool, {"case_number": "CASE-2026-001"}, tool_ctx, {"status": "ok"})
        )


if __name__ == "__main__":
    unittest.main()
