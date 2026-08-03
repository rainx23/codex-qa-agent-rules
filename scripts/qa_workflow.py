#!/usr/bin/env python3
"""Deterministic state transitions for the two-stage QA workflow."""

from __future__ import annotations

import copy
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from qa_contracts import (
    DIMENSIONS, REQUIREMENT_ASPECTS, summarize_confirmations,
    confirmation_question_hash, validate_requirement_model,
)


class WorkflowError(ValueError):
    """Raised when a workflow transition would lose scope or invent a resolution."""


def split_chat_confirmations(
    confirmation_points: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split true blockers from suggestions without creating checkpoint state."""

    blocking = []
    suggested = []
    for point in confirmation_points:
        if not isinstance(point, dict) or point.get("status", "pending") != "pending":
            continue
        target = blocking if point.get("severity") == "blocking" else suggested
        target.append(copy.deepcopy(point))
    return blocking, suggested


def render_chat_confirmation_questions(
    confirmation_points: list[dict[str, Any]],
) -> str:
    """Render all true blockers directly for chat; this function performs no writes."""

    blocking, suggested = split_chat_confirmations(confirmation_points)
    lines: list[str] = []
    if blocking:
        lines.extend(["请一次性确认以下阻断问题：", ""])
        for point in blocking:
            lines.append(
                f"- {point.get('confirmation_id')}：{point.get('question') or point.get('statement')}"
            )
    if suggested:
        if lines:
            lines.append("")
        lines.extend(["建议确认项（不阻塞生成）：", ""])
        for point in suggested:
            lines.append(
                f"- {point.get('confirmation_id')}：{point.get('question') or point.get('statement')}"
            )
    return "\n".join(lines).rstrip() + ("\n" if lines else "")


def render_user_confirmation_markdown(
    confirmations: list[dict[str, Any]],
    *,
    captured_at: str | None = None,
) -> str:
    """Render user answers as one stable, evidence-ready Markdown source."""

    timestamp = captured_at or datetime.now().astimezone().isoformat(timespec="seconds")
    if not confirmations:
        raise WorkflowError("至少需要一条用户确认记录")
    lines = [
        "# 用户确认记录", "",
        "- source_type: user_confirmation",
        f"- captured_at: {timestamp}",
    ]
    seen: set[str] = set()
    for index, item in enumerate(confirmations):
        if not isinstance(item, dict):
            raise WorkflowError(f"confirmation[{index}] 必须是对象")
        required = ("confirmation_id", "question", "user_answer", "normalized_conclusion")
        missing = [
            field for field in required
            if not isinstance(item.get(field), str) or not item[field].strip()
        ]
        if missing:
            raise WorkflowError(f"confirmation[{index}] 缺少字段：{', '.join(missing)}")
        confirmation_id = item["confirmation_id"].strip()
        if confirmation_id in seen:
            raise WorkflowError(f"confirmation_id 重复：{confirmation_id}")
        seen.add(confirmation_id)
        lines.extend([
            "", f"## {confirmation_id}", "",
            f"- confirmation_id: {confirmation_id}",
            f"- 原问题: {item['question'].strip()}",
            f"- 用户原始回答: {item['user_answer'].strip()}",
            f"- 规范化结论: {item['normalized_conclusion'].strip()}",
            f"- captured_at: {timestamp}",
            "- source_type: user_confirmation",
        ])
    return "\n".join(lines).rstrip() + "\n"


def write_user_confirmation(
    output: Path,
    confirmations: list[dict[str, Any]],
    *,
    captured_at: str | None = None,
) -> Path:
    """Write the current chat answer once; no task/run/resume state is created."""

    if output.exists():
        raise WorkflowError(f"用户确认文件已存在，禁止覆盖：{output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        render_user_confirmation_markdown(confirmations, captured_at=captured_at),
        encoding="utf-8",
        newline="\n",
    )
    return output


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
