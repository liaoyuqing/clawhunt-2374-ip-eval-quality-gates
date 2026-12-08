"""转写 CER 指标的手算用例。

所有期望值都是手算：先写出字符序列（已剔除标点与空白），再数编辑距离。
"""

from __future__ import annotations

from ip_eval.metrics.transcript import character_error_rate, levenshtein_distance


def test_levenshtein_identical_is_zero():
    distance, subs, dels, ins = levenshtein_distance(list("abcd"), list("abcd"))
    assert distance == 0
    assert (subs, dels, ins) == (0, 0, 0)


def test_levenshtein_one_substitution():
    # 参考 abc，候选 abd：第 3 个字符被替换
    distance, subs, dels, ins = levenshtein_distance(list("abc"), list("abd"))
    assert distance == 1
    assert (subs, dels, ins) == (1, 0, 0)


def test_levenshtein_one_deletion():
    # 参考 abc，候选 ab：候选少了 1 个字符 => 删除
    distance, subs, dels, ins = levenshtein_distance(list("abc"), list("ab"))
    assert distance == 1
    assert (subs, dels, ins) == (0, 1, 0)


def test_levenshtein_one_insertion():
    # 参考 ab，候选 abc：候选多了 1 个字符 => 插入
    distance, subs, dels, ins = levenshtein_distance(list("ab"), list("abc"))
    assert distance == 1
    assert (subs, dels, ins) == (0, 0, 1)


def test_cer_zero_on_identical():
    # 参考 4 个字符完全一致 => CER = 0/4 = 0
    result = character_error_rate("流程重构", "流程重构")
    assert result['ref_chars'] == 4
    assert result['cer'] == 0.0
    assert result['distance'] == 0


def test_cer_one_of_four_chars_wrong():
    # 参考 "流程重构"（4 字），候选 "流程重九"：第 4 字不同
    # 编辑距离 1 => CER = 1/4 = 0.25 > 0.08 门槛 => 必须判不达标
    result = character_error_rate("流程重构", "流程重九")
    assert result['ref_chars'] == 4
    assert result['distance'] == 1
    assert result['cer'] == 0.25


def test_cer_ignores_punctuation_and_spaces():
    # 标点与空白不参与计算：两者字符序列相同 => CER = 0
    result = character_error_rate("流程，重构。", "流程 重构")
    assert result['ref_chars'] == 4
    assert result['cer'] == 0.0


def test_cer_empty_reference_with_candidate_is_one():
    # 参考为空、候选非空 => 全部算插入，CER = 1.0
    result = character_error_rate("", "abc")
    assert result['cer'] == 1.0
    assert result['insertions'] == 3


def test_cer_both_empty_is_zero():
    result = character_error_rate("", "")
    assert result['cer'] == 0.0
    assert result['distance'] == 0

