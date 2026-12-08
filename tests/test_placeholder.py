"""残留占位符检测的手算用例。"""

from __future__ import annotations

from ip_eval.metrics.placeholder import residual_placeholder_count


def test_no_placeholder():
    # 正文干净 => 0
    result = residual_placeholder_count('这是一段正常的虚构文案。')
    assert result['count'] == 0
    assert result['details'] == []


def test_mustache_placeholder():
    # 双花括号占位符 1 个
    result = residual_placeholder_count('联系人 {{phone}} 请填写。')
    assert result['count'] == 1
    assert result['details'][0]['kind'] == 'mustache'


def test_two_kinds_of_placeholder():
    # 两种占位符各 1 个 => 共 2 个
    result = residual_placeholder_count('联系人 {{phone}}，微信 [REDACTED]。')
    assert result['count'] == 2


def test_redaction_marker_is_not_a_placeholder():
    # 规范脱敏标记不算残留占位符
    result = residual_placeholder_count('联系方式 〔已脱敏〕，邮箱 〔已脱敏〕。')
    assert result['count'] == 0


def test_star_mask_is_a_placeholder():
    # 星号遮罩属于残留占位符
    result = residual_placeholder_count('联系电话 ***')
    assert result['count'] == 1
    assert result['details'][0]['kind'] == 'mask_stars'


def test_bracket_chinese_token():
    # 中文方括号占位
    result = residual_placeholder_count('此处是【占位】内容。')
    assert result['count'] == 1

