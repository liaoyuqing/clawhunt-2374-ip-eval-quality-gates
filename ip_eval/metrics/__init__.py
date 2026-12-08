"""十项质量指标的独立计算函数。

每个函数都是纯函数：入参是样例与产物里的原始字段，出参是 (值, 诊断信息) 或可直接比较的数值。
所有阈值定义在 ip_eval/thresholds.py，报告与 CI 都从那里读，避免两处漂移。
"""

from .transcript import character_error_rate
from .speaker import diarization_error_rate
from .segment import segment_boundary_f1
from .quotes import quote_verbatim_rate, quote_hit_ratio
from .sensitive import sensitive_recall
from .slices import slice_duration_compliance_rate
from .schema import json_schema_pass_rate
from .banned import banned_word_hits
from .placeholder import residual_placeholder_count

__all__ = [
    "character_error_rate",
    "diarization_error_rate",
    "segment_boundary_f1",
    "quote_verbatim_rate",
    "quote_hit_ratio",
    "sensitive_recall",
    "slice_duration_compliance_rate",
    "json_schema_pass_rate",
    "banned_word_hits",
    "residual_placeholder_count",
]
