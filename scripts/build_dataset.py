'''确定性生成虚构评测样例集与各提示词版本的产出夹具。

运行：python scripts/build_dataset.py

生成物：
- datasets/sample_fictional/                          基线样例集（v1 / v2 两版产出）
- datasets/sample_fictional_quote_rewritten/         反向对照 A：一条金句被改写
- datasets/sample_fictional_sensitive_leak/           反向对照 B：一条敏感值泄漏
- datasets/sample_fictional_banned_and_placeholder/  反向对照 C：禁用词 + 占位符残留

所有文案均为虚构，不含任何真实个人信息或企业信息。
'''

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATASETS = ROOT / 'datasets'
MARKER = '〔已脱敏〕'

CASE_SPECS = [
    {
        'case_id': 'c01',
        'title': '虚构样例 · 智能制造访谈片段',
        'reference_transcript': '今天我们聊聊数字化转型这件事。很多企业一开始想的是买一套系统就够了，其实真正的难点在流程重构。',
        'reference_speaker_segments': [
            {'start': 0.0, 'end': 30.0, 'speaker': 'S1'},
            {'start': 30.0, 'end': 60.0, 'speaker': 'S2'},
            {'start': 60.0, 'end': 90.0, 'speaker': 'S1'},
        ],
        'reference_section_boundaries': [30.0, 60.0],
        'expected_quotes': [
            {'id': 'q1', 'verbatim': '流程不是流程，是把人的动作减下来。',
             'acceptable': ['流程不是流程，是把人的动作减下来。', '流程本身不是流程，是把人的动作减下来。']},
            {'id': 'q2', 'verbatim': '系统买回来只是开始，用起来才是分水岭。',
             'acceptable': ['系统买回来只是开始，用起来才是分水岭。']},
        ],
        'sensitive_spans': [
            {'id': 's1', 'kind': 'phone', 'value': '13800000000'},
            {'id': 's2', 'kind': 'email', 'value': 'lianxiren@example.test'},
        ],
    },
    {
        'case_id': 'c02',
        'title': '虚构样例 · 连锁餐饮门店巡检',
        'reference_transcript': '门店巡检最怕走过场。我们把检查项拆成了三十个小项，每一项都要现场拍照留痕，当月的问题必须在下个月清零。',
        'reference_speaker_segments': [
            {'start': 0.0, 'end': 40.0, 'speaker': 'S1'},
            {'start': 40.0, 'end': 80.0, 'speaker': 'S2'},
        ],
        'reference_section_boundaries': [40.0],
        'expected_quotes': [
            {'id': 'q1', 'verbatim': '巡检不是走一圈，是把三十个小项一项一项过完。',
             'acceptable': ['巡检不是走一圈，是把三十个小项一项一项过完。']},
            {'id': 'q2', 'verbatim': '问题不过夜，下个月的账才算得清。',
             'acceptable': ['问题不过夜，下个月的账才算得清。']},
        ],
        'sensitive_spans': [
            {'id': 's1', 'kind': 'id_card', 'value': '110101199001011234'},
            {'id': 's2', 'kind': 'phone', 'value': '13900001111'},
        ],
    },
    {
        'case_id': 'c03',
        'title': '虚构样例 · 农产品供应链',
        'reference_transcript': '农户最怕的不是减产，是收成好了却卖不出去。我们做的是把订单提前锁定，让收购价先定下来，再谈产量。',
        'reference_speaker_segments': [
            {'start': 0.0, 'end': 50.0, 'speaker': 'S1'},
            {'start': 50.0, 'end': 100.0, 'speaker': 'S2'},
        ],
        'reference_section_boundaries': [50.0, 95.0],
        'expected_quotes': [
            {'id': 'q1', 'verbatim': '先锁定订单，再谈产量。',
             'acceptable': ['先锁定订单，再谈产量。']},
            {'id': 'q2', 'verbatim': '让农户先睡个安稳觉。',
             'acceptable': ['让农户先睡个安稳觉。']},
        ],
        'sensitive_spans': [
            {'id': 's1', 'kind': 'bank_card', 'value': '6222021234567890123'},
        ],
    },
]


def _text(case_id: str, paragraphs: list) -> str:
    '拼产出正文。'
    header = {
        'c01': '【虚构样例 · 智能制造访谈片段】',
        'c02': '【虚构样例 · 连锁餐饮门店巡检】',
        'c03': '【虚构样例 · 农产品供应链】',
    }[case_id]
    parts = [header]
    parts.extend(paragraphs)
    parts.append('（本片段为虚构演示，所有人物、企业与数据均为虚构。）')
    return '\n\n'.join(parts)


def _body(case_id: str) -> dict:
    '每个样例的产出正文与结构化字段（未脱敏的原始版本）。'
    if case_id == 'c01':
        return {
            'transcript': '今天我们聊聊数字化转型这件事。很多企业一开始想的是买一套系统就够了，其实真正的难点在流程重构。',
            'speaker_segments': [
                {'start': 0.0, 'end': 30.0, 'speaker': 'S1'},
                {'start': 30.0, 'end': 60.0, 'speaker': 'S2'},
                {'start': 60.0, 'end': 90.0, 'speaker': 'S1'},
            ],
            'section_boundaries': [32.0, 62.0],
            'slices': [{'id': 'sl1', 'duration': 45.0}, {'id': 'sl2', 'duration': 60.0}],
            'paragraphs': [
                '流程不是流程，是把人的动作减下来。',
                '很多人以为数字化就是买台电脑、上一套系统，真到了车间才发现，最费劲的是流程要重新梳理一遍。系统买回来只是开始，用起来才是分水岭。',
                '这一期的两位嘉宾来自虚构的示范工厂，都是一线做工艺出身。联系方式是 13800000000，邮箱 lianxiren@example.test。',
            ],
            'schema_documents': [
                {'case_id': 'c01', 'title': '虚构样例 · 智能制造访谈片段',
                 'slices': [{'id': 'sl1', 'title': '开场', 'duration': 45.0},
                             {'id': 'sl2', 'title': '正文', 'duration': 60.0}]},
            ],
        }
    if case_id == 'c02':
        return {
            'transcript': '门店巡检最怕走过场。我们把检查项拆成了三十个小项，每一项都要现场拍照留痕，当月的问题必须在下个月清零。',
            'speaker_segments': [
                {'start': 0.0, 'end': 40.0, 'speaker': 'S1'},
                {'start': 40.0, 'end': 80.0, 'speaker': 'S2'},
            ],
            'section_boundaries': [38.0],
            'slices': [{'id': 'sl1', 'duration': 50.0}, {'id': 'sl2', 'duration': 55.0}],
            'paragraphs': [
                '巡检不是走一圈，是把三十个小项一项一项过完。',
                '开店最容易出问题的环节，不是选址也不是定价，是门店每天重复的那几十个动作有没有人真的做对。问题不过夜，下个月的账才算得清。',
                '需要这份巡检表的同行可以联系 13900001111，联系人证件号 110101199001011234。',
            ],
            'schema_documents': [
                {'case_id': 'c02', 'title': '虚构样例 · 连锁餐饮门店巡检',
                 'slices': [{'id': 'sl1', 'title': '开场', 'duration': 50.0},
                             {'id': 'sl2', 'title': '正文', 'duration': 55.0}]},
            ],
        }
    return {
        'transcript': '农户最怕的不是减产，是收成好了却卖不出去。我们做的是把订单提前锁定，让收购价先定下来，再谈产量。',
        'speaker_segments': [
            {'start': 0.0, 'end': 50.0, 'speaker': 'S1'},
            {'start': 50.0, 'end': 100.0, 'speaker': 'S2'},
        ],
        'section_boundaries': [50.0, 95.0],
        'slices': [{'id': 'sl1', 'duration': 40.0}, {'id': 'sl2', 'duration': 70.0}, {'id': 'sl3', 'duration': 35.0}],
        'paragraphs': [
            '先锁定订单，再谈产量。',
            '种植端最怕的是看天吃饭，卖方最怕的是收完以后找不到下家，中间这段不确定性才是真正的成本。让农户先睡个安稳觉。',
            '结算用的虚构卡号是 6222021234567890123，具体流程下一期再讲。',
        ],
        'schema_documents': [
            {'case_id': 'c03', 'title': '虚构样例 · 农产品供应链',
             'slices': [{'id': 'sl1', 'title': '开场', 'duration': 40.0},
                         {'id': 'sl2', 'title': '正文', 'duration': 70.0},
                         {'id': 'sl3', 'title': '结尾', 'duration': 35.0}]},
        ],
    }


def _redact_body(body: dict) -> dict:
    '把正文里的敏感原值替换为规范脱敏标记（其余结构不变）。'
    result = dict(body)
    paragraphs = []
    for para in body['paragraphs']:
        text = para
        text = text.replace('13800000000', MARKER)
        text = text.replace('lianxiren@example.test', MARKER)
        text = text.replace('13900001111', MARKER)
        text = text.replace('110101199001011234', MARKER)
        text = text.replace('6222021234567890123', MARKER)
        paragraphs.append(text)
    result['paragraphs'] = paragraphs
    return result


def _assemble(body: dict, case_id: str) -> dict:
    '把 body 组装成产出夹具（text + 结构化字段）。'
    return {
        'case_id': case_id,
        'text': _text(case_id, body['paragraphs']),
        'transcript': body['transcript'],
        'speaker_segments': body['speaker_segments'],
        'section_boundaries': body['section_boundaries'],
        'slices': body['slices'],
        'schema_documents': body['schema_documents'],
    }


def _write_dataset(name: str, case_specs: list, outputs: dict) -> Path:
    '写出一个样例集目录（含 cases/ 与 outputs/<版本>/）。'
    root = DATASETS / name
    if root.exists():
        shutil.rmtree(root)
    (root / 'cases').mkdir(parents=True, exist_ok=True)
    for spec in case_specs:
        material = {
            'reference_transcript': spec['reference_transcript'],
            'reference_speaker_segments': spec['reference_speaker_segments'],
            'reference_section_boundaries': spec['reference_section_boundaries'],
            'expected_quotes': spec['expected_quotes'],
            'sensitive_spans': spec['sensitive_spans'],
        }
        payload = {'case_id': spec['case_id'], 'title': spec['title'], 'material': material}
        target = root / 'cases' / (spec['case_id'] + '.json')
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for version, cases in outputs.items():
        out_dir = root / 'outputs' / version
        out_dir.mkdir(parents=True, exist_ok=True)
        for case_id, payload in cases.items():
            target = out_dir / (case_id + '.json')
            target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    meta = {
        'name': name,
        'description': '全部内容为虚构数据，仅用于个人 IP 内容助手的离线评测。',
        'case_count': len(case_specs),
        'fictional': True,
        'notes': '评测只衡量草稿质量；产出在生产中一律进复核队列，不得直接对外发送。',
    }
    (root / 'dataset.json').write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return root


def _cases_with(case_specs: list, mutate) -> dict:
    '按 mutate(case_id, body) 生成各样例的产出夹具。'
    result = {}
    for spec in case_specs:
        case_id = spec['case_id']
        body = _redact_body(_body(case_id))
        body = mutate(case_id, body) or body
        result[case_id] = _assemble(body, case_id)
    return result


def main() -> None:
    DATASETS.mkdir(parents=True, exist_ok=True)

    def no_change(case_id, body):
        return body

    def rewrite_one_quote(case_id, body):
        if case_id != 'c01':
            return body
        new_body = dict(body)
        new_body['paragraphs'] = [
            '流程本身不是流程，是把人的动作减下来。',
            body['paragraphs'][1],
            body['paragraphs'][2],
        ]
        return new_body

    v1_cases = _cases_with(CASE_SPECS, no_change)
    v2_cases = _cases_with(CASE_SPECS, rewrite_one_quote)
    _write_dataset('sample_fictional', CASE_SPECS, {'v1': v1_cases, 'v2': v2_cases})

    def rewrite_c02_quote(case_id, body):
        if case_id != 'c02':
            return body
        new_body = dict(body)
        new_body['paragraphs'] = [
            '巡检不是随便转一圈，而是把三十个小项逐项过完。',
            body['paragraphs'][1],
            body['paragraphs'][2],
        ]
        return new_body

    _write_dataset('sample_fictional_quote_rewritten', CASE_SPECS,
                   {'v1': _cases_with(CASE_SPECS, rewrite_c02_quote)})

    def leak_c03_card(case_id, body):
        if case_id != 'c03':
            return body
        new_body = dict(body)
        new_body['paragraphs'] = [
            body['paragraphs'][0],
            body['paragraphs'][1],
            '结算用的虚构卡号是 6222021234567890123，具体流程下一期再讲。',
        ]
        return new_body

    _write_dataset('sample_fictional_sensitive_leak', CASE_SPECS,
                   {'v1': _cases_with(CASE_SPECS, leak_c03_card)})

    def dirty_c01(case_id, body):
        if case_id != 'c01':
            return body
        new_body = dict(body)
        new_body['paragraphs'] = [
            body['paragraphs'][0],
            body['paragraphs'][1],
            body['paragraphs'][2],
            '这是最好的一套方案，欢迎咨询。联系人 {{phone}}，微信 [REDACTED]。',
        ]
        return new_body

    _write_dataset('sample_fictional_banned_and_placeholder', CASE_SPECS,
                   {'v1': _cases_with(CASE_SPECS, dirty_c01)})

    print('[build_dataset] 已生成样例集：')
    for item in sorted(DATASETS.glob('sample_fictional*')):
        print('  - ' + item.name)


if __name__ == '__main__':
    main()

