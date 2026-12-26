"""Typed Pydantic data models for Cloud Support Case Triage."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class CustomerInfo(BaseModel):
    name: str
    tier: str
    primary_contact: str


class CaseOwner(BaseModel):
    name: str
    role: str
    team: str


class TamInfo(BaseModel):
    involved: bool
    name: str | None = None
    contributions: list[str] = Field(default_factory=list)


class RootCauseInfo(BaseModel):
    identified: bool
    summary: str


class CaseEvent(BaseModel):
    timestamp: str
    author: str
    role: Literal["Customer", "Support", "TAM"]
    message: str


class SupportCase(BaseModel):
    case_number: str
    title: str
    status: str
    priority: Literal["P1", "P2", "P3", "P4"]
    created_at: str
    updated_at: str
    customer: CustomerInfo
    gcp_services: list[str]
    current_owner: CaseOwner
    tam: TamInfo
    root_cause: RootCauseInfo
    actions_taken: list[str]
    timeline: list[CaseEvent]
    sla_breach_risk: Literal["Low", "Medium", "High", "Critical"]


class SentimentAssessment(BaseModel):
    case_number: str
    sentiment_label: Literal["Positive", "Neutral", "Concerned", "Frustrated", "Critical"]
    sentiment_score: float = Field(
        ...,
        ge=-1.0,
        le=1.0,
        description="Normalized sentiment score from -1.0 (very negative) to +1.0 (very positive).",
    )
    escalation_recommended: bool
    escalation_urgency: Literal["None", "Monitor", "Immediate"]
    signals_detected: list[str] = Field(default_factory=list)
    sla_breach_risk: str


class CaseSummaryReport(BaseModel):
    """Structured 5-part triage summary produced by the agent pipeline."""

    case_number: str
    tldr: str
    affected_gcp_services: list[str]
    root_cause_identified: bool
    root_cause_or_status: str
    current_case_owner: str
    tam_involved: bool
    tam_contribution: str
    sentiment_label: str
    escalation_needed: bool
    escalation_rationale: str
    recommendations_for_customer: list[str]
    recommendations_for_gcp_team: list[str]
