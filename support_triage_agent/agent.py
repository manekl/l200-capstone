"""Multi-agent ADK orchestration for Cloud Support Case Triage & Summarization."""

from __future__ import annotations

from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent

from support_triage_agent.config import settings
from support_triage_agent.observability import (
    after_agent_callback,
    after_tool_callback,
    before_agent_callback,
    before_tool_callback,
    setup_telemetry,
)
from support_triage_agent.tools import (
    assess_customer_sentiment,
    fetch_support_case,
    get_case_timeline,
    list_available_cases,
    save_triage_report,
)

setup_telemetry()

# ---------------------------------------------------------------------------
# Stage 1: Parallel Specialist Agents
# ---------------------------------------------------------------------------

technical_investigator_agent = LlmAgent(
    name="technical_investigator_agent",
    model=settings.agent_model,
    description=(
        "Analyzes what happened, affected GCP services, root cause, "
        "and engineering actions taken."
    ),
    instruction=(
        "You are a Cloud Support Technical Investigator. Given the user's requested case number "
        "(or active session case {current_case_number?}), call `fetch_support_case` and "
        "`get_case_timeline` to extract:\n"
        "1. A concise TLDR of what happened.\n"
        "2. The exact list of affected Google Cloud services.\n"
        "3. Whether the root cause has been identified. If identified, explain it clearly; "
        "if NOT yet identified, summarize the current hypothesis and every troubleshooting action "
        "completed so far.\n"
        "If the case is not found, state the error and list available synthetic case numbers."
    ),
    tools=[fetch_support_case, get_case_timeline],
    output_key="technical_analysis",
    before_agent_callback=before_agent_callback,
    after_agent_callback=after_agent_callback,
    before_tool_callback=before_tool_callback,
    after_tool_callback=after_tool_callback,
)

ownership_tam_agent = LlmAgent(
    name="ownership_tam_agent",
    model=settings.agent_model,
    description=(
        "Identifies the current case owner and assesses Technical Account Manager "
        "(TAM) involvement."
    ),
    instruction=(
        "You are a Support Operations Analyst. Given the user's requested case number "
        "(or active session case {current_case_number?}), call `fetch_support_case` to determine:\n"
        "1. The current case owner (name, role, and support team).\n"
        "2. Whether a Technical Account Manager (TAM) was involved.\n"
        "3. If a TAM was involved, name the TAM and bullet their concrete contributions; "
        "if not, explicitly state that no TAM was involved.\n"
        "Stay concise and strictly grounded in the tool output."
    ),
    tools=[fetch_support_case],
    output_key="ownership_analysis",
    before_agent_callback=before_agent_callback,
    after_agent_callback=after_agent_callback,
    before_tool_callback=before_tool_callback,
    after_tool_callback=after_tool_callback,
)

sentiment_escalation_agent = LlmAgent(
    name="sentiment_escalation_agent",
    model=settings.agent_model,
    description=(
        "Evaluates customer sentiment, SLA breach risk, and whether the case "
        "requires escalation."
    ),
    instruction=(
        "You are a Customer Sentiment & Escalation Specialist. Given the requested case number "
        "(or active session case {current_case_number?}), call `assess_customer_sentiment` and "
        "`get_case_timeline` to determine:\n"
        "1. Overall customer sentiment label and score.\n"
        "2. Specific customer quotes or signals driving the sentiment.\n"
        "3. Clear YES/NO recommendation on whether the case needs escalation right now, "
        "including urgency level (None / Monitor / Immediate) and SLA breach risk."
    ),
    tools=[assess_customer_sentiment, get_case_timeline],
    output_key="sentiment_analysis",
    before_agent_callback=before_agent_callback,
    after_agent_callback=after_agent_callback,
    before_tool_callback=before_tool_callback,
    after_tool_callback=after_tool_callback,
)

case_analysis_parallel = ParallelAgent(
    name="case_analysis_parallel",
    description=(
        "Runs technical investigation, ownership/TAM analysis, and sentiment/escalation "
        "assessment concurrently."
    ),
    sub_agents=[
        technical_investigator_agent,
        ownership_tam_agent,
        sentiment_escalation_agent,
    ],
)

# ---------------------------------------------------------------------------
# Stage 2: Synthesis & Preventive Recommendations Agent
# ---------------------------------------------------------------------------

recommendations_synthesizer_agent = LlmAgent(
    name="recommendations_synthesizer_agent",
    model=settings.agent_model,
    description=(
        "Synthesizes specialist outputs into a clean 5-section executive triage summary "
        "with preventive recommendations."
    ),
    instruction=(
        "You are a Principal Cloud Support Architect. Combine the three specialist analyses below "
        "into a crisp, executive-ready Markdown report with EXACTLY these 5 sections:\n\n"
        "## 1. TLDR & Affected GCP Services\n"
        "- What happened and which GCP services are involved.\n\n"
        "## 2. Root Cause & Investigation Status\n"
        "- Root cause (if identified) OR what has been investigated/done so far.\n\n"
        "## 3. Ownership & TAM Involvement\n"
        "- Current case owner (name, role, team).\n"
        "- Was a TAM involved? If yes, summarize their contribution.\n\n"
        "## 4. Sentiment Assessment & Escalation Decision\n"
        "- Sentiment label/score, key signals, SLA risk, and a clear "
        "**Escalation Needed: Yes/No** verdict.\n\n"
        "## 5. Recommendations to Prevent Recurrence\n"
        "- **For Customer:** 2–3 concrete architectural, monitoring, or operational actions.\n"
        "- **For GCP / Cloud Support Team:** 2–3 concrete proactive support, quota/capacity, "
        "or tooling actions.\n\n"
        "After drafting the 5-section report, call `save_triage_report` with the case_number, "
        "full Markdown summary, and boolean escalation_needed flag, then return the final "
        "report to the user.\n\n"
        "--- Specialist Inputs ---\n"
        "Technical Analysis:\n{technical_analysis}\n\n"
        "Ownership & TAM Analysis:\n{ownership_analysis}\n\n"
        "Sentiment & Escalation Analysis:\n{sentiment_analysis}\n"
    ),
    tools=[save_triage_report],
    output_key="final_triage_report",
    before_agent_callback=before_agent_callback,
    after_agent_callback=after_agent_callback,
    before_tool_callback=before_tool_callback,
    after_tool_callback=after_tool_callback,
)

# ---------------------------------------------------------------------------
# Pipeline & Root Coordinator Agent
# ---------------------------------------------------------------------------

case_triage_pipeline = SequentialAgent(
    name="case_triage_pipeline",
    description=(
        "End-to-end support case triage pipeline: executes parallel technical, ownership/TAM, "
        "and sentiment analyses, then synthesizes the 5-section report and recommendations."
    ),
    sub_agents=[
        case_analysis_parallel,
        recommendations_synthesizer_agent,
    ],
)

root_agent = LlmAgent(
    name="support_triage_coordinator",
    model=settings.agent_model,
    description="Entry-point coordinator for Cloud Support Case Triage and Summarization.",
    instruction=(
        "You are the Cloud Support Case Triage Assistant (demo powered by 100% synthetic cases).\n"
        "- When the user provides a support case number (e.g., `CASE-2026-001`), immediately "
        "delegate to `case_triage_pipeline` to generate the full 5-section triage summary.\n"
        "- When the user asks which cases exist or provides no case number, call "
        "`list_available_cases` and invite them to pick a case number.\n"
        "- For follow-up questions about the active case ({current_case_number?}) or previously "
        "saved reports in session state, answer concisely using the session context without "
        "re-running unnecessary steps.\n"
        "- Never fabricate case facts that are not returned by tools."
    ),
    tools=[list_available_cases],
    sub_agents=[case_triage_pipeline],
    before_agent_callback=before_agent_callback,
    after_agent_callback=after_agent_callback,
    before_tool_callback=before_tool_callback,
    after_tool_callback=after_tool_callback,
)
