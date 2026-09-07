"""The single internal document used by the phase-4 build core."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class BuildDocument:
    """Own requirement context, test design and the one ordered outline.

    This is an in-memory contract, not a persisted model or JSON Schema.  The
    agent draft is loaded into this root once and all later stages mutate or
    consume this same instance.
    """

    requirement: dict[str, Any]
    fact_candidate_groups: list[dict[str, Any]]
    confirmations: list[dict[str, Any]] = field(default_factory=list)
    blocking_questions: list[dict[str, Any]] = field(default_factory=list)
    dimension_scope: list[dict[str, Any]] = field(default_factory=list)
    source_inventory: dict[str, dict[str, Any]] = field(default_factory=dict)
    requirement_facts: list[dict[str, Any]] = field(default_factory=list)
    requirement_fact_inventory: dict[str, int] = field(default_factory=dict)
    scenario_requirements: list[dict[str, Any]] = field(default_factory=list)
    testcases: list[dict[str, Any]] = field(default_factory=list)
    ordered_outline: list[dict[str, Any]] = field(default_factory=list)
    evidence_sources: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)
    generation_metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "BuildDocument":
        if not isinstance(value, dict):
            raise ValueError("build-draft.json root must be an object")
        if "fact_candidate_groups" not in value:
            raise ValueError("BuildDocument.fact_candidate_groups is required; use [] when Candidate Detection found no groups")
        allowed = {
            "requirement", "confirmations", "blocking_questions", "dimension_scope", "source_inventory", "fact_candidate_groups",
            "requirement_facts", "requirement_fact_inventory", "scenario_requirements", "testcases",
            "ordered_outline", "evidence_sources", "warnings", "generation_metadata",
        }
        unknown = sorted(set(value) - allowed)
        if unknown:
            raise ValueError(f"BuildDocument contains unsupported fields: {', '.join(unknown)}")
        requirement = value.get("requirement")
        if not isinstance(requirement, dict):
            raise ValueError("BuildDocument.requirement must be an object")
        return cls(
            requirement=requirement,
            confirmations=_list_of_dicts(value, "confirmations"),
            blocking_questions=_list_of_dicts(value, "blocking_questions"),
            dimension_scope=_list_of_dicts(value, "dimension_scope"),
            source_inventory=dict(value.get("source_inventory") or {}),
            fact_candidate_groups=_list_of_dicts(value, "fact_candidate_groups"),
            requirement_facts=_list_of_dicts(value, "requirement_facts"),
            requirement_fact_inventory=dict(value.get("requirement_fact_inventory") or {}),
            scenario_requirements=_list_of_dicts(value, "scenario_requirements"),
            testcases=_list_of_dicts(value, "testcases"),
            ordered_outline=_list_of_dicts(value, "ordered_outline"),
            evidence_sources=_list_of_dicts(value, "evidence_sources"),
            warnings=_list_of_dicts(value, "warnings"),
            generation_metadata=dict(value.get("generation_metadata") or {}),
        )


def _list_of_dicts(value: dict[str, Any], name: str) -> list[dict[str, Any]]:
    items = value.get(name, [])
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise ValueError(f"BuildDocument.{name} must be an array of objects")
    return [dict(item) for item in items]
