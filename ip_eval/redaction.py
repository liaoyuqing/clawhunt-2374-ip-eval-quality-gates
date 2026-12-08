"""敏感片段识别与脱敏占位替换。

脱敏规则覆盖虚构样例里出现的敏感形态：手机号（含分隔符写法）、身份证号、
银行卡号、邮箱、固定电话。识别到即用统一标记 `〔已脱敏〕` 替换。

注意：`〔已脱敏〕` 是本流水线的**规范脱敏标记**，不是占位符残留；
残留占位符检测针对的是未替换的模板（见 ip_eval/metrics/placeholder.py）。
"""

from __future__ import annotations

import re

REDACTION_MARKER = "〔已脱敏〕"

_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("email", re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")),
    ("id_card", re.compile(r"(?<![0-9A-Za-z])\d{17}[0-9Xx](?![0-9A-Za-z])")),
    ("bank_card", re.compile(r"(?<!\d)\d{16,19}(?!\d)")),
    ("phone", re.compile(r"(?<![0-9\-])1[3-9](?:[\-\s]?\d){9}(?!\d)")),
    ("landline", re.compile(r"(?<!\d)0\d{2,3}\-\d{7,8}(?!\d)")),
)


def detect_sensitive(text: str) -> list[dict]:
    """返回命中的敏感片段列表（按出现顺序，互不重叠）。"""
    spans: list[dict] = []
    taken: list[tuple[int, int]] = []
    for kind, pattern in _RULES:
        for match in pattern.finditer(text or ""):
            start, end = match.start(), match.end()
            if any(not (end <= ts or start >= te) for ts, te in taken):
                continue
            taken.append((start, end))
            spans.append({"kind": kind, "start": start, "end": end, "text": match.group(0)})
    spans.sort(key=lambda item: item["start"])
    return spans


def redact(text: str) -> tuple[str, list[dict]]:
    """把文本中的敏感片段替换为统一脱敏标记，返回 (脱敏后文本, 命中列表)。"""
    spans = detect_sensitive(text)
    if not spans:
        return text or "", []
    chunks: list[str] = []
    cursor = 0
    for span in spans:
        chunks.append((text or "")[cursor:span["start"]])
        chunks.append(REDACTION_MARKER)
        cursor = span["end"]
    chunks.append((text or "")[cursor:])
    return "".join(chunks), spans
