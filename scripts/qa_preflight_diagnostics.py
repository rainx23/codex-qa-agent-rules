#!/usr/bin/env python3
"""UTF-8 diagnostic grouping for QA artifact preflight failures."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any


def repeated_path_pattern(path: str) -> str:
    return re.sub(r"(?:/\d+|\[\d+\])", lambda match: "/*" if match.group(0).startswith("/") else "[*]", path)


def summarize_issues(issues: list[dict[str, str]]) -> dict[str, Any]:
    by_artifact = Counter(str(item.get("artifact", "unknown")) for item in issues)
    by_code = Counter(str(item.get("error_code", "UNKNOWN")) for item in issues)
    paths = Counter(
        repeated_path_pattern(str(item.get("json_pointer", "/"))) for item in issues
    )
    return {
        "total_error_count": len(issues),
        "error_count_by_artifact": dict(sorted(by_artifact.items())),
        "error_count_by_code": dict(sorted(by_code.items())),
        "repeated_path_pattern": [
            {"pattern": pattern, "count": count}
            for pattern, count in sorted(paths.items(), key=lambda item: (-item[1], item[0]))
            if count > 1
        ],
        "errors": issues,
    }
