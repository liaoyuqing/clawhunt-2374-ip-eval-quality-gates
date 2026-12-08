"""提示词集（prompt set）的加载。

目录约定：`<prompt_sets_root>/<version>/prompt_set.json`，例如 `prompt_sets/v1/prompt_set.json`。

```json
{
  "version": "v1",
  "description": "基线提示词",
  "system_prompt": "……",
  "banned_words": ["……"],
  "output_schema": {"type": "object", "…": "…"}
}
```

`banned_words` 与 `output_schema` 都会被评测器读取：前者用于禁用词指标，后者用于
JSON Schema 通过率指标。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PromptSet:
    """一个提示词版本。"""

    version: str
    description: str
    system_prompt: str
    banned_words: tuple[str, ...]
    output_schema: dict
    path: Path


class PromptSetError(Exception):
    """提示词集结构不合法。"""


def load_prompt_set(root: str | Path, version: str) -> PromptSet:
    """按版本号加载提示词集。"""
    root_path = Path(root)
    candidates = [
        root_path / version / "prompt_set.json",
        root_path / f"{version}.json",
        root_path / version,
    ]
    for candidate in candidates:
        if candidate.is_file():
            payload = json.loads(candidate.read_text(encoding="utf-8"))
            banned = payload.get("banned_words") or []
            if not isinstance(banned, list):
                raise PromptSetError(f"提示词集 {candidate} 的 banned_words 必须是数组")
            schema = payload.get("output_schema") or {}
            if not isinstance(schema, dict):
                raise PromptSetError(f"提示词集 {candidate} 的 output_schema 必须是对象")
            return PromptSet(
                version=str(payload.get("version") or version),
                description=str(payload.get("description") or ""),
                system_prompt=str(payload.get("system_prompt") or ""),
                banned_words=tuple(str(w) for w in banned),
                output_schema=schema,
                path=candidate,
            )
    if root_path.is_file():
        payload = json.loads(root_path.read_text(encoding="utf-8"))
        return PromptSet(
            version=str(payload.get("version") or version),
            description=str(payload.get("description") or ""),
            system_prompt=str(payload.get("system_prompt") or ""),
            banned_words=tuple(str(w) for w in (payload.get("banned_words") or [])),
            output_schema=dict(payload.get("output_schema") or {}),
            path=root_path,
        )
    raise PromptSetError(f"找不到提示词版本 {version}（在 {root_path} 下）")
