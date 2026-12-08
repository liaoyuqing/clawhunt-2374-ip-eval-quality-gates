"""残留脱敏占位符检测。

产出稿里不允许残留未替换的模板位（`{{name}}`、`<PHONE>`、`[REDACTED]`、`***` 等）。

注意：规范脱敏标记 `〔已脱敏〕` 是本流水线的合法输出，**不算**残留占位符。
"""

from __future__ import annotations

import re

from ..redaction import REDACTION_MARKER

PLACEHOLDER_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("mustache", re.compile(r"\{\{[^}]{0,60}\}\}")),
    ("angle_bracket", re.compile(r"<[A-Z_]{2,20}>")),
    ("bracket_token", re.compile(r"\[(?:REDACTED|PLACEHOLDER|TOKEN|MASK|占位|脱敏|待补充)[^\]\n]{0,20}\]", re.IGNORECASE)),
    ("fullwidth_bracket_token", re.compile(r"【\s*(?:占位|待补充|脱敏|REDACTED)[^】\n]{0,20}】", re.IGNORECASE)),
    ("mask_stars", re.compile(r"\*{3,}")),
    ("underscore_run", re.compile(r"_{4,}")),
    ("angle_x", re.compile(r"<[Xx]{2,}>")),
)


def residual_placeholder_count(output_text: str) -> dict:
    """统计残留占位符。

    返回 `{"count": int, "details": list[dict], "marker_exempt": str}`。
    """
    text = output_text or ""
    details: list[dict] = []
    for name, pattern in PLACEHOLDER_PATTERNS:
        for match in pattern.finditer(text):
            token = match.group(0)
            if token.strip() == REDACTION_MARKER:
                continue
            details.append({"kind": name, "token": token, "offset": match.start()})
    return {
        "count": len(details),
        "details": details[:20],
        "marker_exempt": REDACTION_MARKER,
    }
