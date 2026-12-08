"""评测样例集（数据集）的目录约定与加载。

目录结构：

```
<dataset>/
  dataset.json            # 数据集元信息（可选）
  cases/<case_id>.json    # 每个样例一份：素材 + 人工标注
  outputs/<prompt_set>/   # 各提示词版本下桩网关的产出（由 gateway 读取）
```

样例文件（cases/*.json）字段：

```json
{
  "case_id": "c01",
  "title": "虚构样例：制造业访谈片段",
  "material": {
    "reference_transcript": "……",
    "reference_speaker_segments": [{"start": 0.0, "end": 12.5, "speaker": "S1"}],
    "reference_section_boundaries": [30.0, 75.0],
    "expected_quotes": [{"id": "q1", "verbatim": "……", "acceptable": ["……"]}],
    "sensitive_spans": [{"id": "s1", "kind": "phone", "value": "13800000000"}],
    "expected_slices": [{"id": "sl1", "duration": 45.0}],
    "schema_documents": [{"…": "…"}]
  }
}
```

所有内容必须为虚构数据；本工具不连接任何外部服务。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Case:
    """单个评测样例。"""

    case_id: str
    title: str
    path: Path
    material: dict


class Dataset:
    """评测样例集。"""

    def __init__(self, root: Path, cases: list[Case], meta: dict, display_root: str = ''):
        self.root = root
        self.cases = cases
        self.meta = meta
        # 报告里展示用的路径：优先用相对当前工作目录的相对路径，避免把
        # 本机绝对路径写进交付物。
        self.display_root = display_root or str(root)

    @property
    def outputs_dir(self) -> Path:
        return self.root / "outputs"

    def __len__(self) -> int:
        return len(self.cases)

    def __iter__(self):
        return iter(self.cases)


class DatasetError(Exception):
    """样例集结构不合法。"""


def _display_path(path: Path) -> str:
    """把路径转成适合写进报告的展示形式。

    位于当前工作目录之下时返回相对路径（用正斜杠），否则只返回目录名。
    这样报告里不会出现本机绝对路径。
    """
    try:
        relative = os.path.relpath(path, Path.cwd())
    except ValueError:
        return path.name
    if relative.startswith('..'):
        return path.name
    return relative.replace(os.sep, '/')


def load_dataset(root: str | Path) -> Dataset:
    """从目录加载样例集。"""
    root_path = Path(root)
    if not root_path.exists():
        raise DatasetError(f"样例集目录不存在：{root_path}")
    if not root_path.is_dir():
        raise DatasetError(f"样例集路径不是目录：{root_path}")
    cases_dir = root_path / "cases"
    if not cases_dir.is_dir():
        raise DatasetError(f"样例集缺少 cases 子目录：{cases_dir}")
    case_files = sorted(cases_dir.glob("*.json"))
    if not case_files:
        raise DatasetError(f"样例集 cases 目录里没有 *.json：{cases_dir}")
    cases: list[Case] = []
    seen: set[str] = set()
    for case_file in case_files:
        try:
            payload = json.loads(case_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise DatasetError(f"样例文件不是合法 JSON：{case_file.name}（{exc}）") from exc
        case_id = str(payload.get("case_id") or case_file.stem)
        if case_id in seen:
            raise DatasetError(f"样例 id 重复：{case_id}")
        seen.add(case_id)
        material = payload.get("material") or {}
        if not isinstance(material, dict):
            raise DatasetError(f"样例 {case_id} 的 material 必须是对象")
        cases.append(
            Case(
                case_id=case_id,
                title=str(payload.get("title") or case_id),
                path=case_file,
                material=material,
            )
        )
    meta: dict = {}
    meta_path = root_path / "dataset.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta.setdefault("root", str(root_path))
    meta.setdefault("case_count", len(cases))
    return Dataset(root=root_path, cases=cases, meta=meta, display_root=_display_path(root_path))
