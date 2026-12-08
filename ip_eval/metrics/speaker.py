"""说话人分离错误率（Diarization Error Rate, DER）。

定义：把候选说话人序列与参考说话人序列按时间对齐后，
`DER = (误判 + 漏判 + 虚警) / 参考说话人总时长`。

采用标准的 rttm 风格区间比较：
- 逐"参考区间"与"候选区间"求重叠时长；
- 重叠时长最大的候选区间即该参考区间的匹配；
- 匹配上的区间：说话人标签不同 -> 误判；标签相同 -> 正确；
- 未匹配上的参考区间 -> 漏判（时长计入错误）；
- 未匹配上的候选区间 -> 虚警（时长计入错误）。
"""

from __future__ import annotations


def _overlap(a_start: float, a_end: float, b_start: float, b_end: float) -> float:
    return max(0.0, min(a_end, b_end) - max(a_start, b_start))


def diarization_error_rate(
    reference_segments: list[dict],
    hypothesis_segments: list[dict],
) -> dict:
    """计算 DER。

    两个参数都是区间列表，元素形如
    `{"start": 0.0, "end": 12.5, "speaker": "S1"}`（单位秒）。
    返回 `{"der": float, "reference_turns": int, "hypothesis_turns": int,
    "correct": float, "confusion": float, "missed": float, "false_alarm": float,
    "reference_duration": float}`。
    """
    ref = sorted(reference_segments or [], key=lambda s: (s["start"], s["end"]))
    hyp = sorted(hypothesis_segments or [], key=lambda s: (s["start"], s["end"]))
    used_hyp = set()
    correct = confusion = missed = 0.0
    for rseg in ref:
        best_idx = None
        best_ov = 0.0
        for idx, hseg in enumerate(hyp):
            if idx in used_hyp:
                continue
            ov = _overlap(rseg["start"], rseg["end"], hseg["start"], hseg["end"])
            if ov > best_ov:
                best_ov = ov
                best_idx = idx
        ref_dur = max(0.0, rseg["end"] - rseg["start"])
        if best_idx is None or best_ov <= 0.0:
            missed += ref_dur
            continue
        used_hyp.add(best_idx)
        hseg = hyp[best_idx]
        if hseg.get("speaker") == rseg.get("speaker"):
            correct += best_ov
        else:
            confusion += best_ov
    false_alarm = 0.0
    for idx, hseg in enumerate(hyp):
        if idx in used_hyp:
            continue
        false_alarm += max(0.0, hseg["end"] - hseg["start"])
    ref_total = sum(max(0.0, s["end"] - s["start"]) for s in ref)
    errors = confusion + missed + false_alarm
    der = errors / ref_total if ref_total > 0 else (0.0 if errors == 0 else 1.0)
    return {
        "der": round(der, 6),
        "reference_turns": len(ref),
        "hypothesis_turns": len(hyp),
        "correct": round(correct, 4),
        "confusion": round(confusion, 4),
        "missed": round(missed, 4),
        "false_alarm": round(false_alarm, 4),
        "reference_duration": round(ref_total, 4),
    }
