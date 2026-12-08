"""模型网关（stub / fixture 模式）。

本单不依赖任何在线大模型：网关默认读取样例集 `outputs/<prompt_set>/<case_id>.json`
里的固定产出（fixture），并按提示词版本套用可复现的"劣化注入"，用来模拟不同提示词
版本的真实差异（转写错字、金句改写、漏脱敏、越界切片、禁用词、占位符残留等）。

这样做的目的：
1. 完全离线、可复现，CI 里不依赖外网；
2. 同一份 fixture 加上不同劣化规则，就能覆盖正向与反向对照两种情形；
3. 未来接真实模型时，只需实现同一个 `ModelGateway.generate()` 接口替换本模块。

注意：劣化注入是**评测夹具**，不是评测逻辑；评测器本身不知道劣化是否存在。
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GatewayResponse:
    """网关产出。"""

    case_id: str
    prompt_set_version: str
    text: str
    payload: dict


class GatewayError(Exception):
    """网关无法产出。"""


class ModelGateway:
    """模型网关接口。"""

    name = "base"

    def generate(self, case, prompt_set) -> GatewayResponse:  # pragma: no cover - 接口
        raise NotImplementedError


class FixtureGateway(ModelGateway):
    """离线夹具网关。"""

    name = "fixture"

    def __init__(self, outputs_dir: Path):
        self.outputs_dir = Path(outputs_dir)

    def fixture_path(self, case_id: str, prompt_set_version: str) -> Path:
        return self.outputs_dir / prompt_set_version / f"{case_id}.json"

    def generate(self, case, prompt_set) -> GatewayResponse:
        path = self.fixture_path(case.case_id, prompt_set.version)
        if not path.is_file():
            raise GatewayError(
                f"找不到产出夹具：{path}（case={case.case_id}, prompt_set={prompt_set.version}）"
            )
        payload = json.loads(path.read_text(encoding="utf-8"))
        text = str(payload.get("text", ""))
        return GatewayResponse(
            case_id=case.case_id,
            prompt_set_version=prompt_set.version,
            text=text,
            payload=payload,
        )


def apply_degradations(payload: dict, degradations: list[dict]) -> dict:
    """按劣化规则改写夹具产出，返回新对象（不修改入参）。

    支持的规则类型：
- `replace_text`：把 `find` 替换成 `replace`（找不到就跳过）；
- `append_text`：在文本末尾追加 `text`；
- `drop_key`：删除 payload 里的某个键；
- `set_key`：给 payload 设置某个键。
    """
    result = copy.deepcopy(payload)
    for rule in degradations or []:
        kind = rule.get("type")
        if kind == "replace_text":
            find = str(rule.get("find", ""))
            replace = str(rule.get("replace", ""))
            if find and find in result.get("text", ""):
                result["text"] = result["text"].replace(find, replace)
        elif kind == "append_text":
            result["text"] = result.get("text", "") + str(rule.get("text", ""))
        elif kind == "drop_key":
            result.pop(str(rule.get("key", "")), None)
        elif kind == "set_key":
            result[str(rule.get("key", ""))] = rule.get("value")
    return result
