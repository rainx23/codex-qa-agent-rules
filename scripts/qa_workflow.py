#!/usr/bin/env python3
"""Deterministic state transitions for the two-stage QA workflow."""

from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any

from file_hash_utils import stable_file_content_hash
from qa_contracts import (
    DIMENSIONS, REQUIREMENT_ASPECTS, summarize_confirmations,
    confirmation_question_hash, validate_requirement_model,
)


class WorkflowError(ValueError):
    """Raised when a workflow transition would lose scope or invent a resolution."""


MINIMAL_CONFIRMATION_CHECKPOINT = "minimal_confirmation_only"
_MINIMAL_CHECKPOINT_FIELDS = {
    "schema_version", "checkpoint_type", "workflow_stage", "run_id",
    "created_at", "captured_timezone", "source_registry", "fact_summary",
    "scope", "confirmation_points", "downstream_artifacts_generated",
}
_FORBIDDEN_CONFIRMATION_ONLY_FIELDS = {
    "acceptance_criteria", "test_dimension_assessment", "condition_matrix",
    "risk_directions", "risks", "coverage_plan", "manifest", "evidence_bundle",
}


def pending_blocking_confirmation_ids(model: dict[str, Any]) -> list[str]:
    """Return pending blocking confirmations for full and minimal checkpoints."""

    return sorted(
        str(point.get("confirmation_id"))
        for point in model.get("confirmation_points", [])
        if isinstance(point, dict)
        and point.get("severity") == "blocking"
        and point.get("status", "pending") == "pending"
        and point.get("confirmation_id")
    )


def _minimal_source_reference(
    item: dict[str, Any],
    source_registry: list[dict[str, Any]],
    *,
    pointer: str,
) -> dict[str, Any]:
    allowed = {"statement", "excerpt", "source_index"}
    if "question" in item:
        allowed.update({
            "confirmation_id", "question", "severity", "reason", "affected_items",
        })
    unexpected = sorted(set(item) - allowed)
    if unexpected:
        raise WorkflowError(
            f"{pointer} contains non-semantic or deterministic fields: {unexpected}"
        )
    excerpt = item.get("excerpt")
    if not isinstance(excerpt, str) or not excerpt.strip():
        raise WorkflowError(f"{pointer}.excerpt must be a non-empty source excerpt")
    source_index = item.get("source_index", 1)
    if not isinstance(source_index, int) or isinstance(source_index, bool):
        raise WorkflowError(f"{pointer}.source_index must be an integer")
    if not 1 <= source_index <= len(source_registry):
        raise WorkflowError(f"{pointer}.source_index is outside the current source list")
    source = source_registry[source_index - 1]
    snapshot = Path(str(source["_absolute_snapshot_path"]))
    lines = snapshot.read_text(encoding="utf-8-sig").replace(
        "\r\n", "\n"
    ).replace("\r", "\n").splitlines()
    wanted = excerpt.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    matches = [
        (index + 1, index + len(wanted))
        for index in range(len(lines) - len(wanted) + 1)
        if lines[index:index + len(wanted)] == wanted
    ]
    if len(matches) != 1:
        raise WorkflowError(
            f"{pointer}.excerpt must identify exactly one physical range in SOURCE-{source_index:03d}"
        )
    line_start, line_end = matches[0]
    return {
        "source_id": source["source_id"],
        "source_type": source["source_type"],
        "storage_type": "snapshot",
        "source_path": None,
        "snapshot_path": source["snapshot_path"],
        "source_record_id": source["source_record_id"],
        "line_start": line_start,
        "line_end": line_end,
        "excerpt": "\n".join(lines[line_start - 1:line_end]),
        "content_hash": source["content_hash"],
        "captured_at": source["captured_at"],
        "captured_timezone": source["captured_timezone"],
        "evidence_status": "current",
    }


def normalize_minimal_confirmation_checkpoint(
    semantic_input: dict[str, Any],
    *,
    run_id: str,
    created_at: str,
    captured_timezone: str,
    source_registry: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build the deliberately small confirmation-only model from semantic input."""

    allowed_root = {"fact_summary", "scope", "confirmations"}
    unexpected = sorted(set(semantic_input) - allowed_root)
    if unexpected:
        raise WorkflowError(f"confirmation input contains unsupported fields: {unexpected}")
    facts = semantic_input.get("fact_summary")
    scope = semantic_input.get("scope")
    confirmations = semantic_input.get("confirmations")
    if not isinstance(facts, list) or not facts:
        raise WorkflowError("fact_summary must be a non-empty array")
    if not isinstance(scope, list) or not scope or any(
        not isinstance(value, str) or not value.strip() for value in scope
    ):
        raise WorkflowError("scope must be a non-empty string array")
    if not isinstance(confirmations, list) or not confirmations:
        raise WorkflowError("confirmations must be a non-empty array")

    normalized_facts: list[dict[str, Any]] = []
    for index, fact in enumerate(facts, start=1):
        if not isinstance(fact, dict) or not isinstance(fact.get("statement"), str):
            raise WorkflowError(f"fact_summary[{index - 1}] must contain statement")
        normalized_facts.append({
            "fact_id": f"FACT-{index:03d}",
            "statement": fact["statement"].strip(),
            "source_reference": _minimal_source_reference(
                fact, source_registry, pointer=f"fact_summary[{index - 1}]"
            ),
        })

    normalized_confirmations: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for index, point in enumerate(confirmations):
        if not isinstance(point, dict):
            raise WorkflowError(f"confirmations[{index}] must be an object")
        confirmation_id = point.get("confirmation_id")
        required_strings = ("confirmation_id", "question", "severity", "reason")
        if any(not isinstance(point.get(field), str) or not point[field].strip()
               for field in required_strings):
            raise WorkflowError(f"confirmations[{index}] is missing required text")
        if confirmation_id in seen_ids:
            raise WorkflowError(f"duplicate confirmation_id: {confirmation_id}")
        seen_ids.add(str(confirmation_id))
        if point["severity"] not in {"blocking", "nonblocking", "suggested"}:
            raise WorkflowError(f"confirmations[{index}].severity is invalid")
        affected = point.get("affected_items")
        if not isinstance(affected, list) or not affected or any(
            not isinstance(value, str) or not value.strip() for value in affected
        ):
            raise WorkflowError(f"confirmations[{index}].affected_items must be non-empty")
        normalized_confirmations.append({
            "confirmation_id": str(confirmation_id),
            "question": point["question"].strip(),
            "severity": point["severity"],
            "reason": point["reason"].strip(),
            "affected_items": [value.strip() for value in affected],
            "status": "pending",
            "source_reference": _minimal_source_reference(
                point, source_registry, pointer=f"confirmations[{index}]"
            ),
        })

    public_registry = [
        {key: value for key, value in source.items() if not key.startswith("_")}
        for source in source_registry
    ]
    return {
        "schema_version": "1.0.0",
        "checkpoint_type": MINIMAL_CONFIRMATION_CHECKPOINT,
        "workflow_stage": "confirmation_only",
        "run_id": run_id,
        "created_at": created_at,
        "captured_timezone": captured_timezone,
        "source_registry": public_registry,
        "fact_summary": normalized_facts,
        "scope": [value.strip() for value in scope],
        "confirmation_points": normalized_confirmations,
        "downstream_artifacts_generated": [],
    }


def validate_minimal_confirmation_checkpoint(
    model: dict[str, Any], *, evidence_root: Path,
) -> list[str]:
    """Validate only the pre-confirmation contract, not the final Requirement model."""

    errors: list[str] = []
    missing = sorted(_MINIMAL_CHECKPOINT_FIELDS - set(model))
    unexpected = sorted(set(model) - _MINIMAL_CHECKPOINT_FIELDS)
    forbidden = sorted(_FORBIDDEN_CONFIRMATION_ONLY_FIELDS & set(model))
    if missing:
        errors.append(f"missing checkpoint fields: {missing}")
    if unexpected:
        errors.append(f"unsupported checkpoint fields: {unexpected}")
    if forbidden:
        errors.append(f"confirmation_only forbids complete-model fields: {forbidden}")
    if model.get("checkpoint_type") != MINIMAL_CONFIRMATION_CHECKPOINT:
        errors.append("checkpoint_type is invalid")
    if model.get("workflow_stage") != "confirmation_only":
        errors.append("workflow_stage must be confirmation_only")
    if model.get("downstream_artifacts_generated") != []:
        errors.append("BLOCKING_CONFIRMATION_DOWNSTREAM_ARTIFACT: downstream list must be empty")
    registry = model.get("source_registry")
    if not isinstance(registry, list) or not registry:
        errors.append("source_registry must be non-empty")
        registry = []
    registry_by_id = {
        item.get("source_id"): item for item in registry if isinstance(item, dict)
    }
    for item in registry:
        if not isinstance(item, dict):
            errors.append("source_registry entries must be objects")
            continue
        path_value = item.get("snapshot_path")
        if not isinstance(path_value, str):
            errors.append("source_registry snapshot_path is required")
            continue
        snapshot = (evidence_root / path_value).resolve()
        if evidence_root.resolve() not in snapshot.parents or not snapshot.is_file():
            errors.append(f"source snapshot is unavailable: {path_value}")
            continue
        if item.get("content_hash") != stable_file_content_hash(snapshot):
            errors.append(f"source content_hash mismatch: {path_value}")
    for collection_name in ("fact_summary", "confirmation_points"):
        values = model.get(collection_name)
        if not isinstance(values, list) or not values:
            errors.append(f"{collection_name} must be non-empty")
            continue
        for index, item in enumerate(values):
            reference = item.get("source_reference") if isinstance(item, dict) else None
            if not isinstance(reference, dict):
                errors.append(f"{collection_name}[{index}].source_reference is required")
                continue
            source = registry_by_id.get(reference.get("source_id"))
            if source is None:
                errors.append(f"{collection_name}[{index}] source_id is not registered")
                continue
            path_value = reference.get("snapshot_path")
            snapshot = (evidence_root / str(path_value)).resolve()
            try:
                lines = snapshot.read_text(encoding="utf-8-sig").replace(
                    "\r\n", "\n"
                ).replace("\r", "\n").splitlines()
                start, end = reference.get("line_start"), reference.get("line_end")
                if not isinstance(start, int) or not isinstance(end, int) or not 1 <= start <= end <= len(lines):
                    raise ValueError("invalid line range")
                excerpt = "\n".join(lines[start - 1:end])
            except (OSError, UnicodeError, ValueError):
                errors.append(f"{collection_name}[{index}] source range is invalid")
                continue
            for field in (
                "source_record_id", "content_hash", "captured_at", "captured_timezone"
            ):
                if reference.get(field) != source.get(field):
                    errors.append(f"{collection_name}[{index}] {field} is not script-bound")
            if reference.get("excerpt") != excerpt:
                errors.append(f"{collection_name}[{index}] excerpt does not match source lines")
    for index, point in enumerate(model.get("confirmation_points", [])):
        if not isinstance(point, dict):
            continue
        for field in ("confirmation_id", "question", "severity", "reason", "affected_items"):
            if not point.get(field):
                errors.append(f"confirmation_points[{index}].{field} is required")
        if point.get("status") != "pending":
            errors.append(f"confirmation_points[{index}].status must be pending")
    return errors


def _formal_generation_readiness(
    model: dict[str, Any], *, evidence_root: Path | None,
) -> tuple[bool, dict[str, int], list[str]]:
    """Require all delivery blockers to be zero and the updated model to be valid."""

    summary = summarize_confirmations(model)
    validation_errors = validate_requirement_model(model, evidence_root=evidence_root)
    ready = (
        model.get("workflow_stage") != "pre_review"
        and summary["blocking_pending_count"] == 0
        and summary["skipped_core_count"] == 0
        and summary["unresolved_core_fact_count"] == 0
        and not validation_errors
    )
    return ready, summary, validation_errors


def parse_confirmation_answers(text: str) -> dict[str, dict[str, str]]:
    """Parse a compact multi-confirmation reply without resolving omitted items."""

    answers: dict[str, dict[str, str]] = {}
    for part in re.split(r"[;；\n]+", text):
        match = re.fullmatch(r"\s*(CONF-[A-Za-z0-9_-]+)\s*[=＝]\s*(.*?)\s*", part)
        if not match or not match.group(2):
            continue
        confirmation_id, answer = match.groups()
        answers[confirmation_id] = {
            "action": "skip" if any(
                token in answer for token in ("跳过", "忽略", "无需", "不用", "不处理")
            ) else "resolve",
            "answer": answer,
        }
    return answers


def prepare_confirmation_checkpoint(
    requirement_model: dict[str, Any],
    original_task_scope: dict[str, Any],
    *,
    checkpoint_id: str,
    created_at: str,
    evidence_root: Path | None = None,
) -> tuple[dict[str, Any], bool]:
    """Save the complete first-stage scan and decide whether phase two starts now."""

    if requirement_model.get("workflow_stage") == "pre_review":
        raise WorkflowError("pre_review 完成后不得自动进入正式用例流程")

    model = copy.deepcopy(requirement_model)
    risk_directions = [
        str(item.get("statement"))
        for item in model.get("risks", [])
        if isinstance(item, dict) and item.get("statement")
    ]
    model["risks"] = []
    model["risk_directions"] = risk_directions
    for assessment in model.get("test_dimension_assessment", []):
        if isinstance(assessment, dict):
            assessment["risk_ids"] = []
            assessment["testcase_ids"] = []
    model["original_task_scope"] = copy.deepcopy(original_task_scope)
    model["confirmation_checkpoint"] = {
        "checkpoint_id": checkpoint_id,
        "created_at": created_at,
        "scan_completed": True,
        "evidence_saved": True,
        "requirement_aspects_scanned": list(REQUIREMENT_ASPECTS),
        "test_dimensions_scanned": list(DIMENSIONS),
        "condition_matrix_assessed": True,
        "confirmation_scan_completed": True,
        "downstream_artifacts_generated": [],
    }
    matrix = model.get("condition_matrix")
    if isinstance(matrix, dict):
        for combination in matrix.get("required_combinations", []):
            if isinstance(combination, dict):
                combination["covered_by_tc_ids"] = []
        summary = matrix.get("coverage_summary")
        if isinstance(summary, dict):
            summary["covered_combination_count"] = 0
    model["workflow_stage"] = "confirmation_only"
    ready, _, _ = _formal_generation_readiness(model, evidence_root=evidence_root)
    if ready:
        model["workflow_stage"] = "formal_generation"
    return model, ready


def apply_confirmation_answers(
    requirement_model: dict[str, Any],
    answers: dict[str, dict[str, str]],
    *,
    reply_evidence: list[dict[str, Any]],
    resolved_at: str,
    fact_updates: dict[str, dict[str, Any]] | None = None,
    acceptance_updates: dict[str, dict[str, Any]] | None = None,
    new_confirmations: list[dict[str, Any]] | None = None,
    evidence_root: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Apply only explicitly answered confirmations and return the minimal invalidation set."""

    model = copy.deepcopy(requirement_model)
    if not reply_evidence or any(
        not isinstance(item, dict) or item.get("source_type") != "user_confirmation"
        for item in reply_evidence
    ):
        raise WorkflowError(
            "CONFIRMATION_DECISION_WITHOUT_SOURCE: 回答必须绑定 user_confirmation Evidence"
        )
    registry_ids = {
        str(item.get("source_id"))
        for item in model.get("source_registry", [])
        if isinstance(item, dict)
    }
    if registry_ids and any(
        str(item.get("source_id")) not in registry_ids for item in reply_evidence
    ):
        raise WorkflowError("CONFIRMATION_DECISION_WITHOUT_SOURCE: 回答 Evidence 未注册")
    points = {
        point.get("confirmation_id"): point
        for point in model.get("confirmation_points", [])
        if isinstance(point, dict)
    }
    unknown = set(answers) - set(points)
    if unknown:
        raise WorkflowError(f"未知 Confirmation：{sorted(unknown)}")
    affected_fact_ids: set[str] = set()
    affected_scope: set[str] = set()
    for confirmation_id, payload in answers.items():
        point = points[confirmation_id]
        if point.get("status") != "pending":
            raise WorkflowError(f"{confirmation_id} 当前状态不是 pending")
        answer = str(payload.get("answer", "")).strip()
        if not answer:
            raise WorkflowError(f"{confirmation_id} 缺少回答内容")
        action = payload.get("action", "resolve")
        expected_hash = point.get("question_hash")
        supplied_hash = payload.get("question_hash") or next(
            (
                item.get("question_hash") for item in reply_evidence
                if item.get("question_hash")
            ),
            None,
        )
        if expected_hash and supplied_hash != expected_hash:
            raise WorkflowError(
                f"CONFIRMATION_QUESTION_MISMATCH: {confirmation_id} 回答未绑定当前问题"
            )
        bound_evidence = copy.deepcopy(reply_evidence)
        for reference in bound_evidence:
            reference["confirmation_id"] = confirmation_id
            if expected_hash:
                reference["question_hash"] = expected_hash
        if action == "skip":
            if not any(
                token in answer for token in ("跳过", "忽略", "无需", "不用", "不处理")
            ):
                raise WorkflowError(
                    f"UNAUTHORIZED_CONFIRMATION_SKIP: {confirmation_id} 缺少明确跳过授权"
                )
            point.update(
                status="skipped",
                skip_reason=answer,
                decision_evidence=bound_evidence,
            )
        elif action == "resolve":
            point.update(
                status="resolved",
                resolution=answer,
                resolution_evidence_references=bound_evidence,
                resolved_at=resolved_at,
            )
        else:
            raise WorkflowError(f"{confirmation_id} action 非法：{action}")
        affected_fact_ids.update(point.get("fact_ids", []))
        affected_scope.update(point.get("impact_scope", []))

    fact_updates = fact_updates or {}
    unrelated_facts = set(fact_updates) - affected_fact_ids
    if unrelated_facts:
        raise WorkflowError(f"不得更新未受本轮回答影响的 Fact：{sorted(unrelated_facts)}")
    facts = {
        fact.get("fact_id"): fact
        for fact in model.get("facts", [])
        if isinstance(fact, dict)
    }
    for fact_id, update in fact_updates.items():
        if fact_id not in facts:
            raise WorkflowError(f"未知 Fact：{fact_id}")
        facts[fact_id].update(copy.deepcopy(update))
    # Readiness validation below reports CONFIRMATION_NOT_APPLIED and keeps the
    # workflow at confirmation_only; it must never auto-resume on this state.

    acceptance_updates = acceptance_updates or {}
    criteria = {
        item.get("criterion_id"): item
        for item in model.get("acceptance_criteria", [])
        if isinstance(item, dict)
    }
    for criterion_id, update in acceptance_updates.items():
        criterion = criteria.get(criterion_id)
        if criterion is None:
            raise WorkflowError(f"未知 Acceptance Criterion：{criterion_id}")
        linked_facts = set(update.get("fact_ids", criterion.get("fact_ids", [])))
        if not linked_facts & affected_fact_ids:
            raise WorkflowError(f"不得更新未受本轮回答影响的 Acceptance Criterion：{criterion_id}")
        criterion.update(copy.deepcopy(update))

    if new_confirmations:
        existing_ids = set(points)
        closed_hashes = {
            str(point.get("question_hash"))
            for point in points.values()
            if point.get("status") in {"resolved", "skipped"} and point.get("question_hash")
        }
        for point in new_confirmations:
            confirmation_id = point.get("confirmation_id")
            if not confirmation_id or confirmation_id in existing_ids:
                raise WorkflowError(f"新增 Confirmation ID 非法或重复：{confirmation_id}")
            candidate = copy.deepcopy(point)
            if not candidate.get("question_hash"):
                namespace = str(candidate.get("source_namespace") or "")
                source_hash = str(candidate.get("requirement_source_hash") or "")
                if namespace and source_hash:
                    candidate["question_hash"] = confirmation_question_hash(
                        namespace,
                        str(confirmation_id),
                        source_hash,
                        str(candidate.get("question", "")),
                    )
            if candidate.get("question_hash") in closed_hashes:
                raise WorkflowError(
                    f"RESOLVED_CONFIRMATION_REOPENED: {confirmation_id} 重开已关闭问题"
                )
            model.setdefault("confirmation_points", []).append(candidate)
            existing_ids.add(confirmation_id)

    model["workflow_stage"] = "confirmation_only"
    ready, summary, validation_errors = _formal_generation_readiness(
        model, evidence_root=evidence_root,
    )
    model["workflow_stage"] = "formal_generation" if ready else "confirmation_only"
    transition = {
        "answered_confirmation_ids": sorted(answers),
        "affected_fact_ids": sorted(affected_fact_ids),
        "affected_scope": sorted(affected_scope),
        "unanswered_confirmation_ids": sorted(
            point.get("confirmation_id")
            for point in model.get("confirmation_points", [])
            if isinstance(point, dict) and point.get("status") == "pending"
        ),
        "invalidate_downstream_models": sorted(affected_scope),
        "auto_resume": ready,
        "next_stage": model["workflow_stage"],
        "readiness_summary": summary,
        "validation_errors": validation_errors,
    }
    return model, transition
