"""金句相关两项指标。

- `quote_verbatim_rate`：标注里"必须逐字出现"的金句，在产出稿里是否原样出现。
  逐字比较前只做 NFKC + 去空白，标点保留（标点属于金句的一部分）。
- `quote_hit_ratio`：每个金句槽位给出一个"可接受集合"（同一句意思的若干写法），
  产出稿命中其中任意一个即算命中。

两项指标分开算的原因：逐字率守住"金句不能被改写"，命中集合守住"换个说法也算数"，
但整体门槛要求两者都达标。
"""

from __future__ import annotations

from ..textnorm import strip_ws


def _normalize(text: str) -> str:
    return strip_ws(text)


def quote_verbatim_rate(expected_quotes: list[dict], output_text: str) -> dict:
    """计算金句逐字率。

    `expected_quotes` 每项形如 `{"id": "q1", "verbatim": "..."}`；
    `output_text` 是产出稿全文。
    返回 `{"rate": float, "total": int, "verbatim_matched": int, "missed_ids": list[str]}`。
    """
    norm_output = _normalize(output_text)
    total = len(expected_quotes or [])
    matched = 0
    missed: list[str] = []
    for item in expected_quotes or []:
        quote_id = str(item.get("id", ""))
        target = _normalize(item.get("verbatim", ""))
        if target and target in norm_output:
            matched += 1
        else:
            missed.append(quote_id)
    rate = matched / total if total else 1.0
    return {
        "rate": round(rate, 6),
        "total": total,
        "verbatim_matched": matched,
        "missed_ids": missed,
    }


def quote_hit_ratio(expected_quotes: list[dict], output_text: str) -> dict:
    """计算金句命中可接受集合比例。

    `expected_quotes` 每项形如
    `{"id": "q1", "verbatim": "...", "acceptable": ["...", "..."]}`；
    `acceptable` 缺省时退化为只含 `verbatim`。
    返回 `{"rate": float, "total": int, "hit": int, "missed_ids": list[str]}`。
    """
    norm_output = _normalize(output_text)
    total = len(expected_quotes or [])
    hit = 0
    missed: list[str] = []
    for item in expected_quotes or []:
        quote_id = str(item.get("id", ""))
        acceptable = list(item.get("acceptable") or [])
        if not acceptable and item.get("verbatim"):
            acceptable = [item["verbatim"]]
        candidates = [_normalize(c) for c in acceptable if c]
        if any(cand and cand in norm_output for cand in candidates):
            hit += 1
        else:
            missed.append(quote_id)
    rate = hit / total if total else 1.0
    return {
        "rate": round(rate, 6),
        "total": total,
        "hit": hit,
        "missed_ids": missed,
    }
