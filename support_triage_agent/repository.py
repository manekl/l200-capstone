"""Pluggable repository layer for support case lookups (synthetic JSON backend)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

from support_triage_agent.config import settings
from support_triage_agent.models import SupportCase


class CaseRepository(Protocol):
    """Interface for retrieving support cases from any backend."""

    def list_case_numbers(self) -> list[dict[str, str]]: ...

    def get_case(self, case_number: str) -> SupportCase | None: ...


class SyntheticJsonCaseRepository:
    """Loads strictly synthetic support cases from a local JSON fixture."""

    def __init__(self, data_path: Path | None = None) -> None:
        self._data_path = data_path or settings.synthetic_cases_path
        self._cases: dict[str, SupportCase] = {}
        self._load()

    def _load(self) -> None:
        raw = json.loads(self._data_path.read_text(encoding="utf-8"))
        for item in raw.get("cases", []):
            case = SupportCase.model_validate(item)
            self._cases[case.case_number.upper()] = case

    def list_case_numbers(self) -> list[dict[str, str]]:
        return [
            {
                "case_number": c.case_number,
                "priority": c.priority,
                "status": c.status,
                "title": c.title,
            }
            for c in self._cases.values()
        ]

    def get_case(self, case_number: str) -> SupportCase | None:
        normalized = case_number.strip().upper()
        return self._cases.get(normalized)


_default_repository: CaseRepository | None = None


def get_repository() -> CaseRepository:
    """Returns the singleton CaseRepository instance."""
    global _default_repository
    if _default_repository is None:
        _default_repository = SyntheticJsonCaseRepository()
    return _default_repository


def set_repository(repo: CaseRepository) -> None:
    """Overrides the repository (useful for unit testing or swapping backends)."""
    global _default_repository
    _default_repository = repo
