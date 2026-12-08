"""命令行入口。

子命令：

- `run`：跑一个样例集 + 一个提示词版本，输出 Markdown 与 JSON 报告；
- `compare`：对比两个提示词版本，逐指标给出差值表；
- `gate`：只判门槛（CI 用），任一门槛不达标退出码非 0。

退出码约定：

- 0：全部门槛达标（或 compare 正常完成）；
- 1：门槛不达标（CI 阻止合并）；
- 2：用法错误 / 样例集或提示词集缺失。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# Windows 控制台默认是 GBK，这里强制标准输出/错误走 UTF-8，避免中文日志乱码。
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

from .dataset import DatasetError, load_dataset
from .evaluator import Evaluator, write_json_report
from .gateway import FixtureGateway, GatewayError
from .prompts import PromptSetError, load_prompt_set
from .report import render_compare, render_markdown

DEFAULT_PROMPT_SETS = 'prompt_sets'
DEFAULT_DATASET = 'datasets/sample_fictional'


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='python -m ip_eval',
        description='个人 IP 内容助手评测脚本（十项质量指标 + 上线质量门槛）',
    )
    sub = parser.add_subparsers(dest='command', required=True)

    run_parser = sub.add_parser('run', help='评测一个样例集在一个提示词版本上的表现')
    run_parser.add_argument('--dataset', default=DEFAULT_DATASET, help='样例集目录')
    run_parser.add_argument('--prompt-set', required=True, help='提示词版本号，如 v1')
    run_parser.add_argument('--prompt-sets-root', default=DEFAULT_PROMPT_SETS, help='提示词集根目录')
    run_parser.add_argument('--out-dir', default=None, help='报告输出目录（默认 reports/<版本>）')
    run_parser.add_argument('--title', default='基线评测报告', help='报告标题')
    run_parser.add_argument('--quiet', action='store_true', help='只输出结论行')

    compare_parser = sub.add_parser('compare', help='对比两个提示词版本，逐指标给出差值')
    compare_parser.add_argument('--dataset', default=DEFAULT_DATASET, help='样例集目录')
    compare_parser.add_argument('--baseline', required=True, help='基线提示词版本')
    compare_parser.add_argument('--candidate', required=True, help='对比提示词版本')
    compare_parser.add_argument('--prompt-sets-root', default=DEFAULT_PROMPT_SETS, help='提示词集根目录')
    compare_parser.add_argument('--out-dir', default=None, help='报告输出目录（默认 reports/compare）')
    compare_parser.add_argument('--json-out', default=None, help='额外输出差值 JSON 路径')

    gate_parser = sub.add_parser('gate', help='只判门槛，任一门槛不达标退出码非 0')
    gate_parser.add_argument('--dataset', default=DEFAULT_DATASET, help='样例集目录')
    gate_parser.add_argument('--prompt-set', required=True, help='提示词版本号')
    gate_parser.add_argument('--prompt-sets-root', default=DEFAULT_PROMPT_SETS, help='提示词集根目录')
    gate_parser.add_argument('--out-dir', default=None, help='报告输出目录')
    return parser


def _resolve_prompt_sets_root(args) -> Path:
    root = Path(args.prompt_sets_root)
    if root.is_dir():
        return root
    fallback = Path(__file__).resolve().parent.parent / DEFAULT_PROMPT_SETS
    if fallback.is_dir():
        return fallback
    return root


def _resolve_dataset(args) -> Path:
    path = Path(args.dataset)
    if path.is_dir():
        return path
    fallback = Path(__file__).resolve().parent.parent / DEFAULT_DATASET
    if fallback.is_dir():
        return fallback
    return path


def _evaluate(args, prompt_set_version: str):
    dataset = load_dataset(_resolve_dataset(args))
    prompt_set = load_prompt_set(_resolve_prompt_sets_root(args), prompt_set_version)
    gateway = FixtureGateway(dataset.outputs_dir)
    evaluator = Evaluator()
    return evaluator.run(dataset, prompt_set, gateway)


def _write_reports(result, out_dir: Path, title: str, quiet: bool) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / 'report.md'
    json_path = out_dir / 'report.json'
    md_path.write_text(render_markdown(result, title), encoding='utf-8')
    write_json_report(result, json_path)
    if not quiet:
        print('[ip_eval] Markdown 报告：' + str(md_path))
        print('[ip_eval] JSON 报告：' + str(json_path))
    return md_path, json_path


def cmd_run(args) -> int:
    try:
        result = _evaluate(args, args.prompt_set)
    except (DatasetError, PromptSetError, GatewayError) as exc:
        print('[ip_eval] 错误：' + str(exc), file=sys.stderr)
        return 2
    out_dir = Path(args.out_dir) if args.out_dir else Path('reports') / result.prompt_set_version
    _write_reports(result, out_dir, args.title, args.quiet)
    print('[ip_eval] 提示词版本：' + result.prompt_set_version)
    print('[ip_eval] 样例数：' + str(result.case_count))
    for metric in result.metrics:
        flag = 'PASS' if metric.passed else 'FAIL'
        print('[ip_eval] ' + flag + ' ' + metric.key + ' = ' + str(metric.value)
            + ' (要求 ' + metric.expected + ')')
    print('[ip_eval] 总门槛：' + ('通过' if result.all_passed else '不通过'))
    return 0 if result.all_passed else 1


def cmd_compare(args) -> int:
    try:
        baseline = _evaluate(args, args.baseline)
        candidate = _evaluate(args, args.candidate)
    except (DatasetError, PromptSetError, GatewayError) as exc:
        print('[ip_eval] 错误：' + str(exc), file=sys.stderr)
        return 2
    out_dir = Path(args.out_dir) if args.out_dir else Path('reports') / 'compare'
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / 'compare.md'
    md_path.write_text(
        render_compare(baseline, candidate, args.baseline, args.candidate), encoding='utf-8')
    payload = {
        'baseline_version': args.baseline,
        'candidate_version': args.candidate,
        'dataset_root': baseline.dataset_root,
        'rows': [],
    }
    for metric in candidate.metrics:
        base_metric = baseline.metric(metric.key)
        payload['rows'].append({
            'key': metric.key,
            'label': metric.label,
            'expected': metric.expected,
            'baseline': base_metric.value,
            'candidate': metric.value,
            'delta': round(metric.value - base_metric.value, 6),
            'baseline_passed': base_metric.passed,
            'candidate_passed': metric.passed,
        })
    json_path = out_dir / 'compare.json'
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('[ip_eval] 对比报告：' + str(md_path))
    print('[ip_eval] 对比 JSON：' + str(json_path))
    print('[ip_eval] 指标 | 基线 | 对比 | 差值')
    for row in payload['rows']:
        print('[ip_eval] ' + row['key'] + ' | ' + str(row['baseline']) + ' | '
            + str(row['candidate']) + ' | ' + str(row['delta']))
    return 0


def cmd_gate(args) -> int:
    try:
        result = _evaluate(args, args.prompt_set)
    except (DatasetError, PromptSetError, GatewayError) as exc:
        print('[ip_eval] 错误：' + str(exc), file=sys.stderr)
        return 2
    out_dir = Path(args.out_dir) if args.out_dir else Path('reports') / 'gate'
    _write_reports(result, out_dir, '门槛判定', True)
    failed = [m for m in result.metrics if not m.passed]
    for metric in failed:
        print('[ip_eval] FAIL ' + metric.key + ' = ' + str(metric.value)
            + ' (要求 ' + metric.expected + ')')
    if failed:
        print('[ip_eval] 门槛不达标，退出码 1（CI 应阻止合并）')
        return 1
    print('[ip_eval] 门槛全部达标，退出码 0')
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == 'run':
        return cmd_run(args)
    if args.command == 'compare':
        return cmd_compare(args)
    if args.command == 'gate':
        return cmd_gate(args)
    parser.print_help()
    return 2

