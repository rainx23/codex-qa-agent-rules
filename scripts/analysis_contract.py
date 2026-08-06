"""Shared requirement-analysis headings and deterministic Evidence rendering."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable


ANALYSIS_SECTION_TITLES = (
    "需求目标", "已确认事实", "业务范围", "Blocking 待确认点", "Evidence 来源",
    "业务背景", "已确认结论", "不在范围内的内容", "功能影响", "页面影响",
    "数据影响", "接口影响", "权限影响", "指标影响", "风险分析", "回归范围",
    "测试策略建议", "SQL/接口/页面验证建议",
)


def render_requirement_evidence(
    source: Path, confirmation: Path | None, attachments: Iterable[Path],
) -> str:
    """Render only real input files without exposing their absolute parent path."""

    base = source.parent.resolve()

    def display(path: Path) -> str:
        resolved = path.resolve()
        try:
            return resolved.relative_to(base).as_posix()
        except ValueError:
            return resolved.name

    lines = [f"- 需求：`{display(source)}`"]
    if confirmation:
        lines.append(f"- 用户确认：`{display(confirmation)}`")
    lines.extend(f"- 附件：`{display(path)}`" for path in attachments)
    return "\n".join(lines)


def replace_requirement_evidence_section(
    text: str, evidence: str, *, before_heading: str,
) -> str:
    """Replace any Agent-authored Evidence and insert the deterministic section."""

    without = re.sub(
        r"(?ms)^##\s+Evidence 来源\s*$\n.*?(?=^##\s+|\Z)", "", text,
    ).rstrip()
    marker = re.search(rf"(?m)^##\s+{re.escape(before_heading)}\s*$", without)
    section = f"## Evidence 来源\n\n{evidence}\n\n"
    if marker:
        return (without[:marker.start()].rstrip() + "\n\n" + section + without[marker.start():].lstrip()).rstrip() + "\n"
    return without + "\n\n" + section.rstrip() + "\n"
