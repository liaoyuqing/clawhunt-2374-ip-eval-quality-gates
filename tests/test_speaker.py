"""说话人 DER 指标的手算用例。

手算口径：参考说话人总时长 T，DER = (误判 + 漏判 + 虚警) / T。
"""

from __future__ import annotations

from ip_eval.metrics.speaker import diarization_error_rate


def test_der_zero_on_identical():
    # 参考与候选完全一致 => 没有任何错误时长 => DER = 0
    segments = [
        {'start': 0.0, 'end': 10.0, 'speaker': 'S1'},
        {'start': 10.0, 'end': 20.0, 'speaker': 'S2'},
    ]
    result = diarization_error_rate(segments, segments)
    assert result['der'] == 0.0
    assert result['reference_duration'] == 20.0
    assert result['confusion'] == 0.0
    assert result['missed'] == 0.0
    assert result['false_alarm'] == 0.0


def test_der_full_confusion():
    # 20 秒参考，说话人标签全部标错 => 误判 20 秒 => DER = 20/20 = 1.0
    reference = [
        {'start': 0.0, 'end': 10.0, 'speaker': 'S1'},
        {'start': 10.0, 'end': 20.0, 'speaker': 'S2'},
    ]
    hypothesis = [
        {'start': 0.0, 'end': 10.0, 'speaker': 'S2'},
        {'start': 10.0, 'end': 20.0, 'speaker': 'S1'},
    ]
    result = diarization_error_rate(reference, hypothesis)
    assert result['confusion'] == 20.0
    assert result['der'] == 1.0


def test_der_half_missed():
    # 参考 2 段共 20 秒，候选只有第 1 段 => 漏判 10 秒 => DER = 10/20 = 0.5
    reference = [
        {'start': 0.0, 'end': 10.0, 'speaker': 'S1'},
        {'start': 10.0, 'end': 20.0, 'speaker': 'S2'},
    ]
    hypothesis = [
        {'start': 0.0, 'end': 10.0, 'speaker': 'S1'},
    ]
    result = diarization_error_rate(reference, hypothesis)
    assert result['missed'] == 10.0
    assert result['der'] == 0.5


def test_der_false_alarm():
    # 参考 10 秒，候选多出 5 秒无对应段落 => 虚警 5 秒 => DER = 5/10 = 0.5
    reference = [
        {'start': 0.0, 'end': 10.0, 'speaker': 'S1'},
    ]
    hypothesis = [
        {'start': 0.0, 'end': 10.0, 'speaker': 'S1'},
        {'start': 12.0, 'end': 17.0, 'speaker': 'S2'},
    ]
    result = diarization_error_rate(reference, hypothesis)
    assert result['false_alarm'] == 5.0
    assert result['der'] == 0.5


def test_der_half_confusion_is_above_threshold():
    # 参考 2 段共 20 秒，第 2 段说话人标错 10 秒 => DER = 10/20 = 0.5 > 0.15 门槛
    reference = [
        {'start': 0.0, 'end': 10.0, 'speaker': 'S1'},
        {'start': 10.0, 'end': 20.0, 'speaker': 'S2'},
    ]
    hypothesis = [
        {'start': 0.0, 'end': 10.0, 'speaker': 'S1'},
        {'start': 10.0, 'end': 20.0, 'speaker': 'S1'},
    ]
    result = diarization_error_rate(reference, hypothesis)
    assert result['confusion'] == 10.0
    assert result['der'] == 0.5


def test_der_quarter_false_alarm_is_above_threshold():
    # 参考 1 段共 20 秒，候选多出 5 秒无对应段落 => 虚警 5 秒 => DER = 5/20 = 0.25 > 0.15 门槛
    reference = [
        {'start': 0.0, 'end': 20.0, 'speaker': 'S1'},
    ]
    hypothesis = [
        {'start': 0.0, 'end': 15.0, 'speaker': 'S1'},
        {'start': 15.0, 'end': 20.0, 'speaker': 'S2'},
    ]
    result = diarization_error_rate(reference, hypothesis)
    assert result['correct'] == 15.0
    assert result['false_alarm'] == 5.0
    assert result['der'] == 0.25
