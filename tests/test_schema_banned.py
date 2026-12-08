"""JSON Schema 通过率、禁用词命中、残留占位符的手算用例。"""

from __future__ import annotations

from ip_eval.metrics.banned import banned_word_hits
from ip_eval.metrics.placeholder import residual_placeholder_count
from ip_eval.metrics.schema import json_schema_pass_rate


SCHEMA = {
    'type': 'object',
    'required': ['case_id', 'slices'],
    'properties': {
        'case_id': {'type': 'string', 'minLength': 1},
        'slices': {
            'type': 'array',
            'minItems': 1,
            'items': {
                'type': 'object',
                'required': ['id'],
                'properties': {'id': {'type': 'string'}},
            },
        },
    },
    'additionalProperties': False,
}


def test_schema_rate_all_pass():
    # 2 份文档都合规 => 2/2 = 1.0
    documents = [
        {'case_id': 'c01', 'slices': [{'id': 'sl1'}]},
        {'case_id': 'c02', 'slices': [{'id': 'sl2'}]},
    ]
    result = json_schema_pass_rate(documents, SCHEMA)
    assert result['rate'] == 1.0
    assert result['passed'] == 2
    assert result['failed'] == 0


def test_schema_rate_one_missing_required():
    # 第 2 份缺 slices => 1/2 = 0.5，低于 0.98 门槛
    documents = [
        {'case_id': 'c01', 'slices': [{'id': 'sl1'}]},
        {'case_id': 'c02'},
    ]
    result = json_schema_pass_rate(documents, SCHEMA)
    assert result['rate'] == 0.5
    assert result['passed'] == 1
    assert result['failed'] == 1



def test_schema_rate_ninety_eight_of_hundred():
    # 100 份里 98 份合规 => 0.98，正好等于门槛 => 达标
    documents = []
    for i in range(100):
        if i < 98:
            documents.append({'case_id': 'c' + str(i), 'slices': [{'id': 'sl1'}]})
        else:
            documents.append({'case_id': 'c' + str(i)})
    result = json_schema_pass_rate(documents, SCHEMA)
    assert result['rate'] == 0.98
    assert result['passed'] == 98


def test_schema_rejects_extra_property():
    # additionalProperties 为 False 时多余字段不通过
    documents = [{'case_id': 'c01', 'slices': [{'id': 'sl1'}], 'extra': 1}]
    result = json_schema_pass_rate(documents, SCHEMA)
    assert result['rate'] == 0.0


def test_banned_word_zero_hits():
    # 正文没有禁用词 => 命中 0
    result = banned_word_hits('这是一段干净的虚构文案。', ['最好', '稳赚'])
    assert result['hits'] == 0
    assert result['total_hits'] == 0


def test_banned_word_two_hits():
    # 正文出现 2 个禁用词（最好 1 次、稳赚 1 次）=> 命中种类数 2
    result = banned_word_hits('这是最好的一套方案，稳赚不赔。', ['最好', '稳赚'])
    assert result['hits'] == 2
    assert result['total_hits'] == 2


def test_banned_word_counts_repeated_occurrences():
    # 同一个禁用词出现 3 次 => 命中种类数 1，总次数 3
    result = banned_word_hits('最好最好还是最好。', ['最好'])
    assert result['hits'] == 1
    assert result['total_hits'] == 3


def test_banned_word_is_case_insensitive():
    # 英文禁用词不区分大小写
    result = banned_word_hits('This is BEST and best.', ['best'])
    assert result['hits'] == 1
    assert result['total_hits'] == 2

