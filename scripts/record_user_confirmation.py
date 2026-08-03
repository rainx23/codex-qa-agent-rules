#!/usr/bin/env python3
"""Save current chat confirmations as one deterministic Markdown evidence source."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from qa_workflow import WorkflowError, write_user_confirmation


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="将当前用户确认答案保存为 user-confirmation.md；不创建任务或恢复状态"
    )
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--record-json",
        action="append",
        required=True,
        help="可重复：包含 confirmation_id/question/user_answer/normalized_conclusion 的 JSON 对象",
    )
    parser.add_argument("--captured-at")
    args = parser.parse_args(argv)
    try:
        records = [json.loads(value) for value in args.record_json]
        output = write_user_confirmation(
            args.output, records, captured_at=args.captured_at
        )
    except (OSError, json.JSONDecodeError, WorkflowError) as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
