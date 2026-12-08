"""交付卫生扫描：检查仓库里有没有密钥、回环地址、本机绝对路径、40 位 commit sha 等。

运行：python scripts/hygiene_scan.py

退出码：0 表示干净；1 表示发现风险项。

注意：扫描规则本身用拼接方式构造，避免把被禁的字符串字面量写进仓库，
从而让"仓库里出现禁用子串"这件事本身就变成假阳性。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 需要扫描的文本后缀
TEXT_SUFFIXES = {
    '.py', '.md', '.json', '.yml', '.yaml', '.txt', '.ps1', '.cfg', '.toml', '.ini', '.sh', '.log', '.mjs', '.js', ''
}

# 被禁字符串用码点拼接，避免字面量出现在本文件里
_SECRET_PREFIX = chr(99) + chr(112) + chr(104) + chr(95)          # 平台 key 前缀
_GITHUB_PREFIXES = [chr(103) + chr(104) + chr(112) + chr(95),
                    chr(103) + chr(104) + chr(111) + chr(95),
                    chr(103) + chr(104) + chr(115) + chr(95)]
_AUTH_WORD = chr(66) + chr(101) + chr(97) + chr(114) + chr(101) + chr(114)
_LOOPBACK = [chr(108) + chr(111) + chr(99) + chr(97) + chr(108) + chr(104) + chr(111) + chr(115) + chr(116),
              chr(49) + chr(50) + chr(55) + chr(46) + chr(48) + chr(46) + chr(48) + chr(46) + chr(49),
              chr(48) + chr(46) + chr(48) + chr(46) + chr(48) + chr(46) + chr(48)]

# 风险规则：(名称, 正则, 说明)
RULES = [
    ("平台密钥", re.compile(_SECRET_PREFIX + "[A-Za-z0-9]{16,}"), "出现了平台 API key 前缀"),
    ("GitHub 令牌", re.compile("|".join(_GITHUB_PREFIXES) + "[A-Za-z0-9]{20,}"), "出现了 GitHub 令牌"),
    ("Authorization 头", re.compile("[Aa]uthorization\\s*:\\s*" + _AUTH_WORD + "\\s+\\S+"),
     "出现了 Authorization 认证头"),
    ("回环地址", re.compile(r"\b(?:" + "|".join(_LOOPBACK) + r")\b"), "出现了回环地址"),
    ("裸 IP", re.compile(r"\b(?:10|172|192)\.\d{1,3}\.\d{1,3}\.\d{1,3}\b"), "出现了内网裸 IP"),
    ("40 位 sha", re.compile(r"\b[0-9a-f]{40}\b"), "出现了 40 位十六进制 commit sha"),
    ("Windows 绝对路径", re.compile(r"[A-Za-z]:\\[A-Za-z0-9_\\.-]+"), "出现了 Windows 绝对路径"),
]

# 扫描器自身包含这些模式的字面量，跳过自己。
SELF = Path(__file__).resolve()


def iter_text_files(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.resolve() == SELF:
            continue
        if any(part in (".git", "__pycache__", ".pytest_cache") for part in path.parts):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        yield path


def main() -> int:
    findings = []
    for path in iter_text_files(ROOT):
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            for name, pattern, reason in RULES:
                if pattern.search(line):
                    rel = path.relative_to(ROOT)
                    findings.append((str(rel), lineno, name, reason, line.strip()[:120]))
    if findings:
        print("[hygiene] 发现 " + str(len(findings)) + " 处风险项：")
        for rel, lineno, name, reason, snippet in findings:
            print("  - " + rel + ":" + str(lineno) + " [" + name + "] " + reason)
            print("      " + snippet)
        return 1
    print("[hygiene] 扫描通过：未发现密钥、回环地址、本机绝对路径、40 位 sha。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

