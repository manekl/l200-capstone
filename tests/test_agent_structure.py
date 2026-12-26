"""Structural tests verifying the multi-agent ADK orchestration topology."""

from __future__ import annotations

import importlib.util
import unittest


@unittest.skipUnless(
    importlib.util.find_spec("google.adk") is not None,
    "google-adk not installed in this environment",
)
class TestAgentStructure(unittest.TestCase):
    def test_root_agent_and_pipeline_topology(self) -> None:
        from support_triage_agent import root_agent

        self.assertEqual(root_agent.name, "support_triage_coordinator")
        self.assertEqual(len(root_agent.sub_agents), 1)

        pipeline = root_agent.sub_agents[0]
        self.assertEqual(pipeline.name, "case_triage_pipeline")
        self.assertEqual(len(pipeline.sub_agents), 2)

        parallel_stage, synth_stage = pipeline.sub_agents
        self.assertEqual(parallel_stage.name, "case_analysis_parallel")
        self.assertEqual(len(parallel_stage.sub_agents), 3)
        specialist_names = {a.name for a in parallel_stage.sub_agents}
        self.assertEqual(
            specialist_names,
            {
                "technical_investigator_agent",
                "ownership_tam_agent",
                "sentiment_escalation_agent",
            },
        )
        self.assertEqual(synth_stage.name, "recommendations_synthesizer_agent")
        self.assertEqual(synth_stage.output_key, "final_triage_report")


if __name__ == "__main__":
    unittest.main()
