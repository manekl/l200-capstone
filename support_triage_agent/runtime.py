"""Session & Memory Service factories and CLI runner for local or Vertex AI execution."""

from __future__ import annotations

import argparse
import asyncio

from google.adk.memory import InMemoryMemoryService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from support_triage_agent.agent import root_agent
from support_triage_agent.config import settings


def build_session_service():
    """Returns VertexAiSessionService when configured, else InMemorySessionService."""
    if settings.use_vertex_memory and settings.google_cloud_project and settings.agent_engine_id:
        from google.adk.sessions import VertexAiSessionService

        return VertexAiSessionService(
            project=settings.google_cloud_project,
            location=settings.google_cloud_location,
            agent_engine_id=settings.agent_engine_id,
        )
    return InMemorySessionService()


def build_memory_service():
    """Returns VertexAiMemoryBankService when configured, else InMemoryMemoryService."""
    if settings.use_vertex_memory and settings.google_cloud_project and settings.agent_engine_id:
        from google.adk.memory import VertexAiMemoryBankService

        return VertexAiMemoryBankService(
            project=settings.google_cloud_project,
            location=settings.google_cloud_location,
            agent_engine_id=settings.agent_engine_id,
        )
    return InMemoryMemoryService()


async def run_triage(prompt: str, user_id: str = "demo-user") -> str:
    """Runs a single prompt through the Support Triage Agent with session & memory services."""
    session_service = build_session_service()
    memory_service = build_memory_service()
    app_name = "cloud_support_triage_agent"

    session = await session_service.create_session(app_name=app_name, user_id=user_id)
    runner = Runner(
        agent=root_agent,
        app_name=app_name,
        session_service=session_service,
        memory_service=memory_service,
    )

    content = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
    final_text = ""
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session.id,
        new_message=content,
    ):
        if event.is_final_response() and event.content and event.content.parts:
            final_text = "".join(part.text or "" for part in event.content.parts)

    await memory_service.add_session_to_memory(session)
    return final_text


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Cloud Support Case Triage Agent.")
    parser.add_argument(
        "--case",
        default="CASE-2026-001",
        help="Synthetic support case number to triage (e.g., CASE-2026-001).",
    )
    args = parser.parse_args()
    output = asyncio.run(run_triage(f"Please triage and summarize {args.case}"))
    print(output)


if __name__ == "__main__":
    main()
