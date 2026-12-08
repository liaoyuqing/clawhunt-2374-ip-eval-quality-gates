"""切片时长合规率。

每个切片有起止时间或直接给出时长；合规区间由门槛配置给出（默认 30~90 秒）。
`合规率 = 合规切片数 / 切片总数`。
"""

from __future__ import annotations


def slice_duration_compliance_rate(
    slices: list[dict],
    min_seconds: float = 30.0,
    max_seconds: float = 90.0,
) -> dict:
    """计算切片时长合规率。

    `slices` 每项形如 `{"id": "sl1", "duration": 45.0}` 或 `{"start": 0.0, "end": 45.0}`。
    返回 `{"rate": float, "total": int, "compliant": int, "violations": list[dict],
    "min_seconds": float, "max_seconds": float}`。
    """
    violations: list[dict] = []
    compliant = 0
    for item in slices or []:
        if "duration" in item:
            duration = float(item["duration"])
        else:
            duration = float(item["end"]) - float(item["start"])
        ok = min_seconds <= duration <= max_seconds
        if ok:
            compliant += 1
        else:
            violations.append(
                {"id": str(item.get("id", "")), "duration": round(duration, 3),
                "reason": "too_short" if duration < min_seconds else "too_long"}
            )
    total = len(slices or [])
    rate = compliant / total if total else 1.0
    return {
        "rate": round(rate, 6),
        "total": total,
        "compliant": compliant,
        "violations": violations,
        "min_seconds": min_seconds,
        "max_seconds": max_seconds,
    }
