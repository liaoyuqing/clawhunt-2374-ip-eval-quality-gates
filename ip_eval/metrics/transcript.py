"""转写字错误率（Character Error Rate, CER）。

定义：`CER = (替换数 + 删除数 + 插入数) / 参考字符数`。
参考序列来自人工标注的转写稿（`reference_transcript`），候选序列来自模型产出（`transcript`）。

实现采用 Levenshtein 编辑距离（带回溯矩阵，支持 Unicode 字符）。
为避免标点与空白差异污染字错误率，比较前统一 NFKC 并剔除标点、符号与空白。
"""

from __future__ import annotations

from ..textnorm import char_sequence


def levenshtein_distance(ref: list, hyp: list) -> tuple:
    """返回 (编辑距离, 替换数, 删除数, 插入数)。

    统计口径以参考序列为基准：
- 删除 = 参考里有、候选里没有；
- 插入 = 候选里有、参考里没有；
- 替换 = 两边都有但字符不同（记在候选位置）。
    """
    n, m = len(ref), len(hyp)
    if n == 0 and m == 0:
        return 0, 0, 0, 0
    if n == 0:
        return m, 0, 0, m
    if m == 0:
        return n, 0, n, 0
    # dist[i][j]：ref[:i] -> hyp[:j] 的最小编辑距离
    dist = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        dist[i][0] = i
    for j in range(1, m + 1):
        dist[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = 0 if ref[i - 1] == hyp[j - 1] else 1
            dist[i][j] = min(
                dist[i - 1][j] + 1,        # 删除
                dist[i][j - 1] + 1,        # 插入
                dist[i - 1][j - 1] + cost, # 替换或保留
            )
    # 回溯统计各类操作
    subs = dels = ins = 0
    i, j = n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0:
            cost = 0 if ref[i - 1] == hyp[j - 1] else 1
            if dist[i][j] == dist[i - 1][j - 1] + cost:
                if cost:
                    subs += 1
                i -= 1
                j -= 1
                continue
        if i > 0 and dist[i][j] == dist[i - 1][j] + 1:
            dels += 1
            i -= 1
            continue
        j -= 1
        ins += 1
    return dist[n][m], subs, dels, ins


def character_error_rate(reference: str, hypothesis: str) -> dict:
    """计算字错误率。

    返回 `{"cer": float, "ref_chars": int, "hyp_chars": int, "substitutions": int,
    "deletions": int, "insertions": int, "distance": int}`。
    参考为空且候选非空时 CER 记为 1.0（全部是插入错误）。
    """
    ref = char_sequence(reference)
    hyp = char_sequence(hypothesis)
    if not ref and not hyp:
        return {
            'cer': 0.0,
            'ref_chars': 0,
            'hyp_chars': 0,
            'substitutions': 0,
            'deletions': 0,
            'insertions': 0,
            'distance': 0,
        }
    dist, sub, dele, ins = levenshtein_distance(ref, hyp)
    cer = dist / len(ref) if ref else 1.0
    return {
        'cer': round(cer, 6),
        'ref_chars': len(ref),
        'hyp_chars': len(hyp),
        'substitutions': sub,
        'deletions': dele,
        'insertions': ins,
        'distance': dist,
    }

