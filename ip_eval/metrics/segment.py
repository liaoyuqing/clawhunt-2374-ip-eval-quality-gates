"""章节边界 F1（容差 ±30 秒）。

把章节边界看成时间点集合：参考边界与候选边界一一配对，
两个边界相差不超过容差（默认 30 秒）即视为同一个边界（双射匹配，不做贪心抢占）。

`precision = 匹配数 / 候选边界数`，`recall = 匹配数 / 参考边界数`，
`F1 = 2PR / (P + R)`。
"""

from __future__ import annotations


def match_boundaries(
    reference: list[float],
    hypothesis: list[float],
    tolerance: float = 30.0,
) -> list[tuple[int, int, float]]:
    """返回匹配上的 (参考下标, 候选下标, 差值秒数) 列表。"""
    ref = sorted(reference or [])
    hyp = sorted(hypothesis or [])
    pairs: list[tuple[float, int, int]] = []
    for i, r in enumerate(ref):
        for j, h in enumerate(hyp):
            diff = abs(r - h)
            if diff <= tolerance:
                pairs.append((diff, i, j))
    pairs.sort()
    used_ref: set[int] = set()
    used_hyp: set[int] = set()
    matched: list[tuple[int, int, float]] = []
    for diff, i, j in pairs:
        if i in used_ref or j in used_hyp:
            continue
        used_ref.add(i)
        used_hyp.add(j)
        matched.append((i, j, round(diff, 3)))
    matched.sort()
    return matched


def segment_boundary_f1(
    reference_boundaries: list[float],
    hypothesis_boundaries: list[float],
    tolerance: float = 30.0,
) -> dict:
    """计算章节边界 F1。

    返回 `{"f1": float, "precision": float, "recall": float, "matched": int,
    "reference_count": int, "hypothesis_count": int, "tolerance": float,
    "mean_abs_diff": float}`。
    """
    ref = list(reference_boundaries or [])
    hyp = list(hypothesis_boundaries or [])
    matched = match_boundaries(ref, hyp, tolerance)
    tp = len(matched)
    precision = tp / len(hyp) if hyp else (1.0 if not ref else 0.0)
    recall = tp / len(ref) if ref else (1.0 if not hyp else 0.0)
    if precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    mean_diff = round(sum(m[2] for m in matched) / tp, 3) if tp else 0.0
    return {
        "f1": round(f1, 6),
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "matched": tp,
        "reference_count": len(ref),
        "hypothesis_count": len(hyp),
        "tolerance": tolerance,
        "mean_abs_diff": mean_diff,
    }
