"""文本归一化工具。

CER（字错误率）与金句匹配使用两套不同的归一化策略：

- CER：NFKC 之后去掉所有空白、标点与符号，只保留字母/数字/汉字，避免把标点差异算进错误率。
- 金句匹配：NFKC 之后只去掉空白，保留标点，避免"逐字率"被标点排版差异干扰。
"""

from __future__ import annotations

import re
import unicodedata

_WS_RE = re.compile(r'\s+')
_DROP_CATEGORIES = ('P', 'Z', 'C', 'S')


def nfkc(text: str) -> str:
    '统一全角/半角与兼容字符。'
    return unicodedata.normalize('NFKC', text or '')


def strip_ws(text: str) -> str:
    'NFKC + 去掉全部空白（用于金句逐字匹配）。'
    return _WS_RE.sub('', nfkc(text))


def strip_punct_ws(text: str) -> str:
    'NFKC + 去掉全部空白、标点、符号（用于 CER 的字符序列）。'
    out = []
    for ch in nfkc(text):
        if ch.isspace():
            continue
        if unicodedata.category(ch)[0] in _DROP_CATEGORIES:
            continue
        out.append(ch)
    return ''.join(out)


def char_sequence(text: str) -> list:
    '返回参与 CER 计算的字符序列。'
    return list(strip_punct_ws(text))

