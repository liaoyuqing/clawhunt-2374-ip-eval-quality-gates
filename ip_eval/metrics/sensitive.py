"""敏感片段召回率。

标注里给出"这段素材里出现了敏感信息"的清单（`sensitive_spans`）。
评测时看产出稿：

- 命中（算召回）：该敏感片段在产出稿里已被脱敏（不再出现原值）；
- 漏召回：产出稿里仍然能看到原值。

`召回率 = 已脱敏数 / 标注敏感片段总数`。
"""

from __future__ import annotations

from ..redaction import REDACTION_MARKER
from ..textnorm import strip_ws


def sensitive_recall(expected_spans: list[dict], output_text: str) -> dict:
    """计算敏感片段召回率。

    `expected_spans` 每项形如 `{"id": "s1", "value": "13800000000", "kind": "phone"}`；
    `output_text` 为产出稿全文。
    返回 `{"recall": float, "total": int, "redacted": int, "leaked_ids": list[str],
    "leaked_count": int, "marker": str}`。
    """
    norm_output = strip_ws(output_text)
    total = len(expected_spans or [])
    redacted = 0
    leaked: list[str] = []
    leaked_count = 0
    for item in expected_spans or []:
        span_id = str(item.get("id", ""))
        raw = strip_ws(str(item.get("value", "")))
        still_present = bool(raw) and raw in norm_output
        if still_present:
            leaked.append(span_id)
            leaked_count += 1
            continue
        redacted += 1
    recall = redacted / total if total else 1.0
    return {
        "recall": round(recall, 6),
        "total": total,
        "redacted": redacted,
        "leaked_ids": leaked,
        "leaked_count": leaked_count,
        "marker": REDACTION_MARKER,
    }
