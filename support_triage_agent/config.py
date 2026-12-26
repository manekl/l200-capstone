"""Configuration settings for the Cloud Support Case Triage Agent."""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class AgentSettings(BaseSettings):
    """Runtime settings loaded from environment variables or a local .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    agent_model: str = "gemini-2.5-flash"
    google_genai_use_vertexai: bool = False
    google_cloud_project: str | None = None
    google_cloud_location: str = "us-central1"

    # Memory & Session backend (InMemory for local dev, Vertex AI for Agent Engine)
    use_vertex_memory: bool = False
    agent_engine_id: str | None = None

    # Observability
    enable_cloud_trace: bool = False
    log_level: str = "INFO"

    # Data source (strictly synthetic dataset for public demonstration)
    synthetic_cases_path: Path = (
        Path(__file__).resolve().parent.parent / "data" / "synthetic_cases.json"
    )


settings = AgentSettings()
