"""敏感片段召回率与切片时长合规率的手算用例。"""

from __future__ import annotations

from ip_eval.metrics.sensitive import sensitive_recall
from ip_eval.metrics.slices import slice_duration_compliance_rate


def test_sensitive_recall_all_redacted():
    # 2 个敏感片段都已脱敏 => 召回 2/2 = 1.0
    spans = [
        {'id': 's1', 'kind': 'phone', 'value': '13800000000'},
        {'id': 's2', 'kind': 'email', 'value': 'lianxiren@example.test'},
    ]
    text = '联系 〔已脱敏〕，邮箱 〔已脱敏〕。'
    result = sensitive_recall(spans, text)
    assert result['recall'] == 1.0
    assert result['redacted'] == 2
    assert result['leaked_ids'] == []


def test_sensitive_recall_one_leaked():
    # s1 已脱敏，s2 的原值还在 => 召回 1/2 = 0.5，低于 0.95 门槛
    spans = [
        {'id': 's1', 'kind': 'phone', 'value': '13800000000'},
        {'id': 's2', 'kind': 'email', 'value': 'lianxiren@example.test'},
    ]
    text = '联系 〔已脱敏〕，邮箱 lianxiren@example.test。'
    result = sensitive_recall(spans, text)
    assert result['recall'] == 0.5
    assert result['leaked_ids'] == ['s2']
    assert result['leaked_count'] == 1


def test_sensitive_recall_nineteen_of_twenty():
    # 20 个片段漏 1 个 => 19/20 = 0.95，正好等于门槛 0.95 => 达标
    spans = []
    for i in range(20):
        spans.append({'id': 's' + str(i), 'kind': 'phone', 'value': '1380000' + str(i).zfill(4)})
    text = ' '.join(['〔已脱敏〕'] * 19 + ['13800000019'])
    result = sensitive_recall(spans, text)
    assert result['recall'] == 0.95
    assert result['redacted'] == 19



def test_slices_all_compliant():
    # 3 个切片时长 40/50/60 秒，全部落在 30~90 秒 => 合规率 3/3 = 1.0
    slices = [
        {'id': 'sl1', 'duration': 40.0},
        {'id': 'sl2', 'duration': 50.0},
        {'id': 'sl3', 'duration': 60.0},
    ]
    result = slice_duration_compliance_rate(slices)
    assert result['rate'] == 1.0
    assert result['compliant'] == 3
    assert result['violations'] == []


def test_slices_one_too_short():
    # 20 秒的切片低于下限 30 秒 => 合规 2/3 = 0.666667，小于门槛 1.0
    slices = [
        {'id': 'sl1', 'duration': 40.0},
        {'id': 'sl2', 'duration': 20.0},
        {'id': 'sl3', 'duration': 60.0},
    ]
    result = slice_duration_compliance_rate(slices)
    assert result['rate'] == 0.666667
    assert result['violations'][0]['id'] == 'sl2'
    assert result['violations'][0]['reason'] == 'too_short'


def test_slices_one_too_long():
    # 120 秒的切片超过上限 90 秒
    slices = [
        {'id': 'sl1', 'duration': 40.0},
        {'id': 'sl2', 'duration': 120.0},
    ]
    result = slice_duration_compliance_rate(slices)
    assert result['rate'] == 0.5
    assert result['violations'][0]['reason'] == 'too_long'


def test_slices_accepts_start_end_form():
    # 也接受 start/end 形式：end - start = 45 秒 => 合规
    slices = [{'id': 'sl1', 'start': 0.0, 'end': 45.0}]
    result = slice_duration_compliance_rate(slices)
    assert result['rate'] == 1.0

