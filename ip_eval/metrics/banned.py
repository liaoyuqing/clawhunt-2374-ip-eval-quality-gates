"""禁用词命中数。

禁用词表来自提示词集配置（`banned_words`），评测时在产出稿全文里逐词匹配（不区分大小写）。
门槛：命中数必须为 0。
"""

from __future__ import annotations


def banned_word_hits(output_text: str, banned_words: list[str]) -> dict:
    """统计禁用词命中。

    返回 `{"hits": int, "total_hits": int, "details": list[dict],
    "banned_word_count": int}`；`hits` 是命中的禁用词种类数，`total_hits` 是出现总次数。
    """
    text = (output_text or "").lower()
    details: list[dict] = []
    total_hits = 0
    for word in banned_words or []:
        needle = str(word).strip().lower()
        if not needle:
            continue
        count = text.count(needle)
        if count:
            details.append({"word": str(word), "count": count})
            total_hits += count
    return {
        "hits": len(details),
        "total_hits": total_hits,
        "details": details,
        "banned_word_count": len([w for w in (banned_words or []) if str(w).strip()]),
    }
