"""金句逐字率与命中可接受集合比例的手算用例。"""

from __future__ import annotations

from ip_eval.metrics.quotes import quote_hit_ratio, quote_verbatim_rate


def test_verbatim_rate_all_present():
    # 2 条金句都原样出现 => 2/2 = 1.0
    quotes = [
        {'id': 'q1', 'verbatim': '先锁定订单，再谈产量。'},
        {'id': 'q2', 'verbatim': '让农户先睡个安稳觉。'},
    ]
    text = '今天聊聊供应链。先锁定订单，再谈产量。让农户先睡个安稳觉。'
    result = quote_verbatim_rate(quotes, text)
    assert result['rate'] == 1.0
    assert result['verbatim_matched'] == 2
    assert result['missed_ids'] == []


def test_verbatim_rate_one_rewritten():
    # q1 原样出现，q2 被改写（先睡个安稳觉 变成 睡得踏实）
    # 逐字率 = 1/2 = 0.5，小于门槛 1.0 => 必须判不达标
    quotes = [
        {'id': 'q1', 'verbatim': '先锁定订单，再谈产量。'},
        {'id': 'q2', 'verbatim': '让农户先睡个安稳觉。'},
    ]
    text = '先锁定订单，再谈产量。让农户睡得踏实。'
    result = quote_verbatim_rate(quotes, text)
    assert result['rate'] == 0.5
    assert result['verbatim_matched'] == 1
    assert result['missed_ids'] == ['q2']


def test_verbatim_rate_ignores_whitespace_only():
    # 空白差异不算改写：去掉空白后仍能逐字命中
    quotes = [{'id': 'q1', 'verbatim': '先锁定订单，再谈产量。'}]
    text = '先锁定订单， 再谈产量。'
    result = quote_verbatim_rate(quotes, text)
    assert result['rate'] == 1.0



def test_hit_ratio_accepts_alternative_wording():
    # q1 的可接受集合里有两种写法，产出用了第二种 => 命中
    quotes = [{
        'id': 'q1',
        'verbatim': '流程不是流程，是把人的动作减下来。',
        'acceptable': ['流程不是流程，是把人的动作减下来。', '流程本身不是流程，是把人的动作减下来。'],
    }]
    text = '流程本身不是流程，是把人的动作减下来。'
    result = quote_hit_ratio(quotes, text)
    assert result['rate'] == 1.0
    assert result['hit'] == 1


def test_hit_ratio_miss_when_none_matches():
    # 两种写法都没出现 => 命中率 0
    quotes = [{
        'id': 'q1',
        'verbatim': '流程不是流程，是把人的动作减下来。',
        'acceptable': ['流程不是流程，是把人的动作减下来。', '流程本身不是流程，是把人的动作减下来。'],
    }]
    text = '流程这种东西，说白了就是把人累的那些步骤砍掉。'
    result = quote_hit_ratio(quotes, text)
    assert result['rate'] == 0.0
    assert result['missed_ids'] == ['q1']


def test_hit_ratio_three_of_five_is_above_floor():
    # 5 个槽位命中 3 个 => 0.6，正好等于门槛 0.6 => 达标
    quotes = []
    for i in range(5):
        quotes.append({'id': 'q' + str(i), 'verbatim': '原句' + str(i)})
    text = '原句0 原句1 原句2'
    result = quote_hit_ratio(quotes, text)
    assert result['rate'] == 0.6
    assert result['hit'] == 3


def test_hit_ratio_falls_back_to_verbatim_when_no_acceptable_list():
    # 没给 acceptable 集合时退化为只匹配 verbatim
    quotes = [{'id': 'q1', 'verbatim': '只认这一句'}]
    result = quote_hit_ratio(quotes, '只认这一句')
    assert result['rate'] == 1.0

