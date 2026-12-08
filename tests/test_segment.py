"""章节边界 F1 指标的手算用例（容差 30 秒）。

手算口径：匹配数 TP，precision = TP/候选数，recall = TP/参考数，F1 = 2PR/(P+R)。
"""

from __future__ import annotations

from ip_eval.metrics.segment import match_boundaries, segment_boundary_f1


def test_f1_one_on_all():
    # 参考 3 个边界、候选 3 个边界，全部在容差内匹配 => P 和 R 都是 1 => F1 = 1.0
    reference = [10.0, 40.0, 70.0]
    hypothesis = [12.0, 38.0, 72.0]
    result = segment_boundary_f1(reference, hypothesis)
    assert result['f1'] == 1.0
    assert result['precision'] == 1.0
    assert result['recall'] == 1.0
    assert result['matched'] == 3


def test_f1_boundary_at_exact_tolerance():
    # 差 30 秒正好落在容差边界（小于等于 30 算匹配）
    result = segment_boundary_f1([30.0], [60.0])
    assert result['matched'] == 1
    assert result['f1'] == 1.0
    assert result['mean_abs_diff'] == 30.0


def test_f1_outside_tolerance_is_miss():
    # 差 31 秒超出容差 => 一个都没匹配上 => F1 = 0
    result = segment_boundary_f1([30.0], [61.0])
    assert result['matched'] == 0
    assert result['f1'] == 0.0



def test_f1_half_missing_boundary():
    # 参考 2 个边界、候选 1 个，命中 1 个 => P = 1/1 = 1，R = 1/2 = 0.5
    # F1 = 2*1*0.5/(1+0.5) = 0.666667，小于 0.7 门槛
    result = segment_boundary_f1([10.0, 50.0], [12.0])
    assert result['precision'] == 1.0
    assert result['recall'] == 0.5
    assert round(result['f1'], 6) == 0.666667


def test_f1_extra_hypothesis_boundary_lowers_precision():
    # 参考 1 个边界、候选 2 个（1 个匹配、1 个多出）
    # P = 1/2 = 0.5，R = 1/1 = 1 => F1 = 2*0.5*1/1.5 = 0.666667
    result = segment_boundary_f1([10.0], [10.0, 90.0])
    assert result['precision'] == 0.5
    assert result['recall'] == 1.0
    assert round(result['f1'], 6) == 0.666667


def test_match_boundaries_is_one_to_one():
    # 一个参考边界不能同时匹配两个候选边界
    matched = match_boundaries([10.0], [10.0, 11.0])
    assert len(matched) == 1


def test_f1_empty_reference_and_hypothesis():
    result = segment_boundary_f1([], [])
    assert result['f1'] == 1.0

