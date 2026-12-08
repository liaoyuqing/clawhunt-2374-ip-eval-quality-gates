"""评测引擎：跑完一个样例集的一个提示词版本，算出十项指标并给出门槛结论。

评测口径：
- 所有比率型指标一律用 **micro 平均**（分子分母分别全局求和后再相除），
  避免小样例被放大；per-case 明细仍会写进 JSON 报告便于定位。
- 门槛判定读 ip_eval/thresholds.py，报告与 CI 共用同一份定义。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .dataset import Case, Dataset
from .gateway import FixtureGateway, ModelGateway
from .metrics import (
    banned_word_hits,
    character_error_rate,
    diarization_error_rate,
    json_schema_pass_rate,
    quote_hit_ratio,
    quote_verbatim_rate,
    residual_placeholder_count,
    segment_boundary_f1,
    sensitive_recall,
    slice_duration_compliance_rate,
)
from .prompts import PromptSet
from .thresholds import DEFAULT_THRESHOLDS, ThresholdSet


@dataclass
class MetricResult:
    """单项指标结果。"""

    key: str
    label: str
    value: float
    expected: str
    op: str
    threshold: float
    passed: bool
    unit: str = ""
    detail: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "label": self.label,
            "value": self.value,
            "expected": self.expected,
            "op": self.op,
            "threshold": self.threshold,
            "passed": self.passed,
            "unit": self.unit,
            "detail": self.detail,
        }


@dataclass
class EvaluationResult:
    """一次评测（一个样例集 × 一个提示词版本）的完整结果。"""

    dataset_root: str
    prompt_set_version: str
    case_count: int
    metrics: list[MetricResult]
    per_case: list[dict]
    all_passed: bool
    thresholds: dict

    def metric(self, key: str) -> MetricResult:
        for item in self.metrics:
            if item.key == key:
                return item
        raise KeyError(key)

    def to_dict(self) -> dict:
        return {
            "dataset_root": self.dataset_root,
            "prompt_set_version": self.prompt_set_version,
            "case_count": self.case_count,
            "all_passed": self.all_passed,
            "thresholds": self.thresholds,
            "metrics": [m.to_dict() for m in self.metrics],
            "per_case": self.per_case,
        }


class Evaluator:
    """评测器。"""

    def __init__(self, thresholds: ThresholdSet = DEFAULT_THRESHOLDS):
        self.thresholds = thresholds

    def run(
        self,
        dataset: Dataset,
        prompt_set: PromptSet,
        gateway: ModelGateway | None = None,
    ) -> EvaluationResult:
        """跑全流程，返回十项指标 + 门槛结论。"""
        gateway = gateway or FixtureGateway(dataset.outputs_dir)
        per_case: list[dict] = []
        agg = {
            "cer_distance": 0,
            "cer_ref_chars": 0,
            "der_errors": 0.0,
            "der_ref_duration": 0.0,
            "tp": 0,
            "hyp_boundaries": 0,
            "ref_boundaries": 0,
            "quotes_total": 0,
            "quotes_verbatim": 0,
            "quotes_hit": 0,
            "sensitive_total": 0,
            "sensitive_redacted": 0,
            "slices_total": 0,
            "slices_compliant": 0,
            "schema_total": 0,
            "schema_passed": 0,
            "banned_hits": 0,
            "placeholder_count": 0,
        }
        for case in dataset:
            case_detail = self._run_case(case, prompt_set, gateway, agg)
            per_case.append(case_detail)
        metrics = self._build_metrics(agg)
        all_passed = all(m.passed for m in metrics)
        return EvaluationResult(
            dataset_root=dataset.display_root,
            prompt_set_version=prompt_set.version,
            case_count=len(per_case),
            metrics=metrics,
            per_case=per_case,
            all_passed=all_passed,
            thresholds=self.thresholds.as_dict(),
        )

    def _run_case(
        self,
        case: Case,
        prompt_set: PromptSet,
        gateway: ModelGateway,
        agg: dict,
    ) -> dict:
        material = case.material
        response = gateway.generate(case, prompt_set)
        payload = response.payload
        text = response.text

        cer = character_error_rate(
            material.get("reference_transcript", ""),
            payload.get("transcript", ""),
        )
        agg["cer_distance"] += cer["distance"]
        agg["cer_ref_chars"] += cer["ref_chars"]

        der = diarization_error_rate(
            material.get("reference_speaker_segments", []),
            payload.get("speaker_segments", []),
        )
        agg["der_errors"] += der["confusion"] + der["missed"] + der["false_alarm"]
        agg["der_ref_duration"] += der["reference_duration"]

        seg = segment_boundary_f1(
            material.get("reference_section_boundaries", []),
            payload.get("section_boundaries", []),
            tolerance=self.thresholds.segment_tolerance_seconds,
        )
        agg["tp"] += seg["matched"]
        agg["hyp_boundaries"] += seg["hypothesis_count"]
        agg["ref_boundaries"] += seg["reference_count"]

        verbatim = quote_verbatim_rate(material.get("expected_quotes", []), text)
        agg["quotes_total"] += verbatim["total"]
        agg["quotes_verbatim"] += verbatim["verbatim_matched"]

        hit = quote_hit_ratio(material.get("expected_quotes", []), text)
        agg["quotes_hit"] += hit["hit"]

        sens = sensitive_recall(material.get("sensitive_spans", []), text)
        agg["sensitive_total"] += sens["total"]
        agg["sensitive_redacted"] += sens["redacted"]

        slices = slice_duration_compliance_rate(
            payload.get("slices", []),
            min_seconds=self.thresholds.slice_min_seconds,
            max_seconds=self.thresholds.slice_max_seconds,
        )
        agg["slices_total"] += slices["total"]
        agg["slices_compliant"] += slices["compliant"]

        schema = json_schema_pass_rate(
            payload.get("schema_documents", []),
            prompt_set.output_schema,
        )
        agg["schema_total"] += schema["total"]
        agg["schema_passed"] += schema["passed"]

        banned = banned_word_hits(text, list(prompt_set.banned_words))
        agg["banned_hits"] += banned["hits"]

        placeholder = residual_placeholder_count(text)
        agg["placeholder_count"] += placeholder["count"]

        return {
            "case_id": case.case_id,
            "title": case.title,
            "text_length": len(text),
            "cer": cer,
            "der": der,
            "segment": seg,
            "quote_verbatim": verbatim,
            "quote_hit": hit,
            "sensitive": sens,
            "slices": slices,
            "schema": schema,
            "banned": banned,
            "placeholder": placeholder,
        }

    def _build_metrics(self, agg: dict) -> list[MetricResult]:
        th = self.thresholds

        cer_value = (agg["cer_distance"] / agg["cer_ref_chars"]) if agg["cer_ref_chars"] else 0.0
        der_value = (agg["der_errors"] / agg["der_ref_duration"]) if agg["der_ref_duration"] else 0.0
        precision = agg["tp"] / agg["hyp_boundaries"] if agg["hyp_boundaries"] else 0.0
        recall = agg["tp"] / agg["ref_boundaries"] if agg["ref_boundaries"] else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
        verbatim_value = (agg["quotes_verbatim"] / agg["quotes_total"]) if agg["quotes_total"] else 1.0
        hit_value = (agg["quotes_hit"] / agg["quotes_total"]) if agg["quotes_total"] else 1.0
        sens_value = (agg["sensitive_redacted"] / agg["sensitive_total"]) if agg["sensitive_total"] else 1.0
        slice_value = (agg["slices_compliant"] / agg["slices_total"]) if agg["slices_total"] else 1.0
        schema_value = (agg["schema_passed"] / agg["schema_total"]) if agg["schema_total"] else 1.0

        values = {
            "transcript_cer": cer_value,
            "speaker_der": der_value,
            "segment_boundary_f1": f1,
            "quote_verbatim_rate": verbatim_value,
            "quote_hit_ratio": hit_value,
            "sensitive_recall": sens_value,
            "slice_duration_compliance_rate": slice_value,
            "json_schema_pass_rate": schema_value,
            "banned_word_hits": float(agg["banned_hits"]),
            "residual_placeholder_count": float(agg["placeholder_count"]),
        }
        details = {
            "transcript_cer": {
                "distance": agg["cer_distance"],
                "reference_chars": agg["cer_ref_chars"],
            },
            "speaker_der": {
                "error_seconds": round(agg["der_errors"], 4),
                "reference_seconds": round(agg["der_ref_duration"], 4),
            },
            "segment_boundary_f1": {
                "matched": agg["tp"],
                "reference_boundaries": agg["ref_boundaries"],
                "hypothesis_boundaries": agg["hyp_boundaries"],
            },
            "quote_verbatim_rate": {
                "verbatim_matched": agg["quotes_verbatim"],
                "quote_slots": agg["quotes_total"],
            },
            "quote_hit_ratio": {
                "hit": agg["quotes_hit"],
                "quote_slots": agg["quotes_total"],
            },
            "sensitive_recall": {
                "redacted": agg["sensitive_redacted"],
                "sensitive_spans": agg["sensitive_total"],
            },
            "slice_duration_compliance_rate": {
                "compliant": agg["slices_compliant"],
                "slices": agg["slices_total"],
            },
            "json_schema_pass_rate": {
                "passed": agg["schema_passed"],
                "documents": agg["schema_total"],
            },
            "banned_word_hits": {"total_hits": agg["banned_hits"]},
            "residual_placeholder_count": {"count": agg["placeholder_count"]},
        }

        results: list[MetricResult] = []
        for threshold in th.thresholds:
            value = values[threshold.key]
            results.append(
                MetricResult(
                    key=threshold.key,
                    label=threshold.label,
                    value=round(value, 6),
                    expected=threshold.format_expected(),
                    op=threshold.op,
                    threshold=threshold.value,
                    passed=threshold.evaluate(value),
                    unit=threshold.unit,
                    detail=details.get(threshold.key, {}),
                )
            )
        return results


def write_json_report(result: EvaluationResult, path: str | Path) -> Path:
    """写出 JSON 报告。"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(result.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return target
