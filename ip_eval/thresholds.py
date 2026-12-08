"""十项指标的门槛定义（单一事实来源）。

报告生成、CI 门槛判定、compare 差值表都读这里，避免多处硬编码漂移。

方向约定：
- `max`：越小越好，实测值必须 <= 门槛值；
- `min`：越大越好，实测值必须 >= 门槛值；
- `eq`：必须精确等于门槛值。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Threshold:
    """单项门槛。"""

    key: str
    label: str
    op: str
    value: float
    unit: str = ""
    description: str = ""

    def evaluate(self, observed: float) -> bool:
        """按方向判断实测值是否达标。"""
        if self.op == "max":
            return observed <= self.value + 1e-12
        if self.op == "min":
            return observed >= self.value - 1e-12
        if self.op == "eq":
            return abs(observed - self.value) <= 1e-12
        raise ValueError(f"未知门槛方向：{self.op}")

    def format_expected(self) -> str:
        if self.op == "max":
            return f"<= {self.value:g}{self.unit}"
        if self.op == "min":
            return f">= {self.value:g}{self.unit}"
        return f"== {self.value:g}{self.unit}"


@dataclass(frozen=True)
class ThresholdSet:
    """一组门槛 + 与之配套的展示元数据。"""

    thresholds: tuple[Threshold, ...]
    segment_tolerance_seconds: float = 30.0
    slice_min_seconds: float = 30.0
    slice_max_seconds: float = 90.0
    extras: dict = field(default_factory=dict)

    def get(self, key: str) -> Threshold:
        for item in self.thresholds:
            if item.key == key:
                return item
        raise KeyError(f"未知门槛项：{key}")

    def as_dict(self) -> dict:
        return {
            "segment_tolerance_seconds": self.segment_tolerance_seconds,
            "slice_min_seconds": self.slice_min_seconds,
            "slice_max_seconds": self.slice_max_seconds,
            "thresholds": [
                {
                    "key": t.key,
                    "label": t.label,
                    "op": t.op,
                    "value": t.value,
                    "unit": t.unit,
                    "description": t.description,
                    "expected": t.format_expected(),
                }
                for t in self.thresholds
            ],
        }


DEFAULT_THRESHOLDS = ThresholdSet(
    thresholds=(
        Threshold(
            key="transcript_cer",
            label="转写 CER",
            op="max",
            value=0.08,
            unit="",
            description="字错误率（替换+删除+插入）/ 参考字符数",
        ),
        Threshold(
            key="speaker_der",
            label="说话人 DER",
            op="max",
            value=0.15,
            unit="",
            description="说话人分离错误率（误判+漏判+虚警）/ 参考说话人时长",
        ),
        Threshold(
            key="segment_boundary_f1",
            label="章节边界 F1",
            op="min",
            value=0.7,
            unit="",
            description="章节边界匹配 F1，容差 ±30 秒",
        ),
        Threshold(
            key="quote_verbatim_rate",
            label="金句逐字率",
            op="eq",
            value=1.0,
            unit="",
            description="必须逐字出现的金句在产出稿中原样出现的比例",
        ),
        Threshold(
            key="quote_hit_ratio",
            label="金句命中可接受集合比例",
            op="min",
            value=0.6,
            unit="",
            description="每个金句槽位命中可接受集合中任意一个的比例",
        ),
        Threshold(
            key="sensitive_recall",
            label="敏感片段召回率",
            op="min",
            value=0.95,
            unit="",
            description="标注的敏感片段在产出稿中被正确脱敏的比例",
        ),
        Threshold(
            key="slice_duration_compliance_rate",
            label="切片时长合规率",
            op="eq",
            value=1.0,
            unit="",
            description="切片时长落在允许区间内的比例",
        ),
        Threshold(
            key="json_schema_pass_rate",
            label="JSON Schema 通过率",
            op="min",
            value=0.98,
            unit="",
            description="结构化产出通过 Schema 校验的比例",
        ),
        Threshold(
            key="banned_word_hits",
            label="禁用词命中",
            op="eq",
            value=0.0,
            unit="",
            description="产出稿中命中禁用词的种类数",
        ),
        Threshold(
            key="residual_placeholder_count",
            label="残留脱敏占位符",
            op="eq",
            value=0.0,
            unit="",
            description="产出稿中残留未替换模板位的个数",
        ),
    ),
)

METRIC_ORDER: tuple[str, ...] = tuple(t.key for t in DEFAULT_THRESHOLDS.thresholds)

THRESHOLD_BY_KEY = {t.key: t for t in DEFAULT_THRESHOLDS.thresholds}
