"""Markdown 报告渲染，以及 compare 子命令的逐指标差值表。

报告固定包含：
- 抬头声明（样例均为虚构；评测只衡量草稿质量；产出进复核队列；AI 不计算金额）；
- 十项指标的总表（实测值 / 门槛 / 结论）；
- 门槛不通过项的失败长相；
- 逐样例明细。
"""

from __future__ import annotations

from .evaluator import EvaluationResult, MetricResult

DISCLAIMER_LINES = (
    '> **数据与用途声明**：本报告使用的全部评测样例均为**虚构数据**，不包含任何真实个人信息或企业信息。',
    '> 本评测**只衡量草稿质量**；评测通过的产出在生产中仍一律进入**人工复核队列**，不得直接对外发送。',
    '> 本评测流水线**不计算金额**，也不做任何与金额相关的判断。',
)


def _fmt(value) -> str:
    '数值格式化：整数不带小数点，其余最多保留 4 位小数。'
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if abs(value - round(value)) < 1e-12:
        return str(int(round(value)))
    return ('%.4f' % value).rstrip('0').rstrip('.')


def _stat_cell(detail: dict) -> str:
    '把指标附带的统计量渲染成表格单元格。'
    parts = []
    for key, value in (detail or {}).items():
        parts.append(str(key) + '=' + _fmt(value))
    return '；'.join(parts) if parts else '-'


def _state(passed: bool) -> str:
    '达标状态文案。'
    return '✅ 通过' if passed else '❌ 不通过'


def _signed(value: float) -> str:
    '带符号的差值。'
    if abs(value) < 1e-12:
        return '0'
    return ('+' if value > 0 else '-') + _fmt(abs(value))


def _is_improvement(metric: MetricResult, delta: float) -> bool:
    '按指标方向判断差值是变好还是变差。'
    if abs(delta) < 1e-12:
        return True
    if metric.op == 'max':
        return delta < 0
    if metric.op == 'min':
        return delta > 0
    return metric.passed


def _describe_failure(metric: MetricResult) -> str:
    '给失败项写一句失败长相，方便看报告的人直接定位。'
    detail = metric.detail or {}
    key = metric.key
    if key == 'quote_verbatim_rate':
        matched = detail.get('verbatim_matched')
        slots = detail.get('quote_slots')
        return ('必须逐字的金句只有 ' + str(matched) + ' / ' + str(slots)
                + ' 条原样出现，说明产出把金句改写成了同义说法。')
    if key == 'quote_hit_ratio':
        hit = detail.get('hit')
        slots = detail.get('quote_slots')
        return ('金句槽位命中可接受集合的只有 ' + str(hit) + ' / ' + str(slots) + ' 条。')
    if key == 'sensitive_recall':
        spans = detail.get('sensitive_spans')
        redacted = detail.get('redacted')
        return ('标注的敏感片段共 ' + str(spans) + ' 个，只脱敏了 ' + str(redacted)
                + ' 个，说明还有原值残留在产出里。')
    if key == 'banned_word_hits':
        return '产出里出现了禁用词，门槛要求命中数为 0，必须拦下。'
    if key == 'residual_placeholder_count':
        return '产出里残留了未替换的模板位（占位符）。'
    if key == 'slice_duration_compliance_rate':
        slices = detail.get('slices')
        compliant = detail.get('compliant')
        return (str(slices) + ' 个切片里只有 ' + str(compliant)
                + ' 个时长落在允许区间，说明有切片过短或过长。')
    if key == 'json_schema_pass_rate':
        docs = detail.get('documents')
        passed = detail.get('passed')
        return (str(docs) + ' 份结构化产出里只有 ' + str(passed) + ' 份通过 Schema 校验。')
    if key == 'transcript_cer':
        dist = detail.get('distance')
        ref = detail.get('reference_chars')
        return ('编辑距离 ' + str(dist) + ' 个字符，参考总长 ' + str(ref) + ' 个字符。')
    if key == 'speaker_der':
        err = detail.get('error_seconds')
        total = detail.get('reference_seconds')
        return ('说话人错误时长 ' + str(err) + ' 秒 / 参考总时长 ' + str(total) + ' 秒。')
    if key == 'segment_boundary_f1':
        ref_b = detail.get('reference_boundaries')
        hyp_b = detail.get('hypothesis_boundaries')
        matched = detail.get('matched')
        return ('参考边界 ' + str(ref_b) + ' 个、产出边界 ' + str(hyp_b)
                + ' 个，容差内只匹配上 ' + str(matched) + ' 个。')
    return ('实测 ' + _fmt(metric.value) + '，要求 ' + metric.expected + '。')



def render_markdown(result: EvaluationResult, title: str = '基线评测报告') -> str:
    '渲染 Markdown 报告。'
    lines: list = []
    state = '通过' if result.all_passed else '不通过'
    lines.append('# 个人 IP 内容助手评测报告 · ' + title)
    lines.append('')
    lines.append('- 样例集：`' + result.dataset_root + '`')
    lines.append('- 提示词版本：`' + result.prompt_set_version + '`')
    lines.append('- 样例数：' + str(result.case_count))
    lines.append('- 总门槛结论：**' + state + '**')
    lines.append('')
    for line in DISCLAIMER_LINES:
        lines.append(line)
    lines.append('')
    lines.append('## 一、十项指标总表')
    lines.append('')
    lines.append('| # | 指标 | 实测值 | 门槛 | 结论 | 统计量 |')
    lines.append('| --- | --- | --- | --- | --- | --- |')
    for index, metric in enumerate(result.metrics, start=1):
        row = '| ' + str(index) + ' | ' + metric.label + ' | '
        row += _fmt(metric.value) + ' | ' + metric.expected + ' | '
        row += _state(metric.passed) + ' | ' + _stat_cell(metric.detail) + ' |'
        lines.append(row)
    lines.append('')
    failed = [m for m in result.metrics if not m.passed]
    lines.append('## 二、门槛结论')
    lines.append('')
    if failed:
        lines.append('有 ' + str(len(failed)) + ' 项门槛未达标，CI 任务将以非 0 退出码阻止合并：')
        lines.append('')
        for metric in failed:
            lines.append('- **' + metric.label + '**：实测 ' + _fmt(metric.value))
            lines.append('，要求 ' + metric.expected + '。')
    else:
        lines.append('十项门槛全部达标，CI 任务退出码为 0。')
    lines.append('')
    lines.append('### 不达标项的失败长相')
    lines.append('')
    if failed:
        for metric in failed:
            lines.append('- **' + metric.label + '**：' + _describe_failure(metric))
    else:
        lines.append('- 无（本次评测没有不达标项）。')
    lines.append('')
    lines.append('## 三、逐样例明细')
    lines.append('')
    lines.append('| 样例 | 标题 | CER | DER | 边界F1 | 金句逐字 | 金句命中 | 敏感召回 | 切片合规 | Schema | 禁用词 | 占位符 |')
    lines.append('| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |')
    for case in result.per_case:
        row = '| ' + str(case['case_id']) + ' | ' + str(case['title']) + ' | '
        row += _fmt(case['cer']['cer']) + ' | ' + _fmt(case['der']['der']) + ' | '
        row += _fmt(case['segment']['f1']) + ' | '
        row += _fmt(case['quote_verbatim']['rate']) + ' | ' + _fmt(case['quote_hit']['rate']) + ' | '
        row += _fmt(case['sensitive']['recall']) + ' | ' + _fmt(case['slices']['rate']) + ' | '
        row += _fmt(case['schema']['rate']) + ' | '
        row += str(case['banned']['hits']) + ' | ' + str(case['placeholder']['count']) + ' |'
        lines.append(row)
    lines.append('')
    lines.append('## 四、复现命令')
    lines.append('')
    lines.append('```bash')
    lines.append('python -m ip_eval run --dataset ' + result.dataset_root + ' \\')
    lines.append('    --prompt-set ' + result.prompt_set_version + ' \\')
    lines.append('    --out-dir reports/' + result.prompt_set_version)
    lines.append('```')
    lines.append('')
    return '\n'.join(lines)



def render_compare(
    baseline: EvaluationResult,
    candidate: EvaluationResult,
    baseline_version: str,
    candidate_version: str,
) -> str:
    '渲染 compare 子命令的逐指标差值表。'
    lines: list = []
    base_state = '通过' if baseline.all_passed else '不通过'
    cand_state = '通过' if candidate.all_passed else '不通过'
    lines.append('# 提示词版本对比（compare）')
    lines.append('')
    lines.append('- 基线版本：`' + baseline_version + '`（总门槛：' + base_state + '）')
    lines.append('- 对比版本：`' + candidate_version + '`（总门槛：' + cand_state + '）')
    lines.append('- 样例集：`' + baseline.dataset_root + '`')
    lines.append('- 样例数：基线 ' + str(baseline.case_count) + ' / 对比 ' + str(candidate.case_count))
    lines.append('')
    for line in DISCLAIMER_LINES:
        lines.append(line)
    lines.append('')
    lines.append('## 逐指标差值表')
    lines.append('')
    lines.append('| # | 指标 | 门槛 | 基线 | 对比 | 差值 | 变化 |')
    lines.append('| --- | --- | --- | --- | --- | --- | --- |')
    for index, metric in enumerate(candidate.metrics, start=1):
        base_metric = baseline.metric(metric.key)
        delta = metric.value - base_metric.value
        if abs(delta) < 1e-12:
            change = '持平'
        else:
            change = '变好' if _is_improvement(metric, delta) else '变差'
        row = '| ' + str(index) + ' | ' + metric.label + ' | ' + metric.expected + ' | '
        row += _fmt(base_metric.value) + ' | ' + _fmt(metric.value) + ' | '
        row += _signed(delta) + ' | ' + change + ' |'
        lines.append(row)
    lines.append('')
    lines.append('## 门槛状态变化')
    lines.append('')
    lines.append('| 指标 | 基线 | 对比 |')
    lines.append('| --- | --- | --- |')
    for metric in candidate.metrics:
        base_metric = baseline.metric(metric.key)
        base_ok = '通过' if base_metric.passed else '不通过'
        cand_ok = '通过' if metric.passed else '不通过'
        lines.append('| ' + metric.label + ' | ' + base_ok + ' | ' + cand_ok + ' |')
    lines.append('')
    lines.append('## 复现命令')
    lines.append('')
    lines.append('```bash')
    lines.append('python -m ip_eval compare \\')
    lines.append('    --dataset ' + baseline.dataset_root + ' \\')
    lines.append('    --baseline ' + baseline_version + ' --candidate ' + candidate_version)
    lines.append('```')
    lines.append('')
    return '\n'.join(lines)

