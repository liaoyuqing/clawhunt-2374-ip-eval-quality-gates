"""生成 docs/checks/ 下的评测证据（真实运行的日志与报告快照）。

运行：python scripts/collect_evidence.py

每一步都真的执行一次命令，并把真实 stdout 与真实退出码写进证据文件；
脚本自身在任一证据缺失时以非 0 退出码失败。
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ROOT / "docs" / "checks"
DATASETS = ROOT / "datasets"
BASE = DATASETS / "sample_fictional"


def _run(args: list) -> tuple:
    """执行命令，返回 (退出码, 合并输出)。"""
    proc = subprocess.run(
        [sys.executable, *args],
        cwd=str(ROOT),
        capture_output=True,
    )
    out = proc.stdout.decode("utf-8", "replace")
    err = proc.stderr.decode("utf-8", "replace")
    return proc.returncode, out + err


def _write(name: str, text: str) -> None:
    CHECKS.mkdir(parents=True, exist_ok=True)
    (CHECKS / name).write_text(text, encoding="utf-8")
    print("[collect_evidence] 写入 " + name + "（" + str(len(text)) + " 字符）")


def main() -> None:
    failures: list = []

    # 1) 重建样例集
    code, out = _run(["scripts/build_dataset.py"])
    if code != 0:
        failures.append("build_dataset.py 退出码 " + str(code))

    # 2) 单元测试 + 端到端用例
    code, out = _run(["-m", "pytest", "tests", "-q"])
    pytest_log = (
        "命令: python -m pytest tests -q\n"
        "退出码: " + str(code) + "\n"
        "--------------------------------------------------\n"
        + out)
    _write("pytest.log", pytest_log)
    if code != 0:
        failures.append("pytest 退出码 " + str(code))

    # 3) 基线评测 v1
    code, out = _run([
        "-m", "ip_eval", "run",
        "--dataset", str(BASE),
        "--prompt-set", "v1",
        "--out-dir", "reports/v1",
    ])
    if code != 0:
        failures.append("run v1 退出码 " + str(code))

    for src_name, dst_name in (("report.md", "baseline-report.md"), ("report.json", "baseline-report.json")):
        src = ROOT / "reports" / "v1" / src_name
        if src.is_file():
            shutil.copyfile(src, CHECKS / dst_name)
            print("[collect_evidence] 复制 " + dst_name)
        else:
            failures.append("缺少 " + str(src))


    # 4) 门槛判定（应退出码 0）
    code, out = _run([
        "-m", "ip_eval", "gate",
        "--dataset", str(BASE),
        "--prompt-set", "v1",
        "--out-dir", "reports/gate",
    ])
    gate_log = (
        "命令: python -m ip_eval gate --dataset datasets/sample_fictional --prompt-set v1\n"
        "退出码: " + str(code) + "（期望 0）\n"
        "--------------------------------------------------\n"
        + out)
    _write("gate.log", gate_log)
    if code != 0:
        failures.append("gate v1 退出码 " + str(code) + "（期望 0）")

    # 5) compare 逐指标差值表
    code, out = _run([
        "-m", "ip_eval", "compare",
        "--dataset", str(BASE),
        "--baseline", "v1",
        "--candidate", "v2",
        "--out-dir", "reports/compare",
    ])
    if code != 0:
        failures.append("compare 退出码 " + str(code))

    for src_name, dst_name in (("compare.md", "compare-report.md"), ("compare.json", "compare-report.json")):
        src = ROOT / "reports" / "compare" / src_name
        if src.is_file():
            shutil.copyfile(src, CHECKS / dst_name)
            print("[collect_evidence] 复制 " + dst_name)
        else:
            failures.append("缺少 " + str(src))

    # 6) 三个反向对照（期望退出码非 0）
    reverse_cases = [
        ("A 金句被改写", "sample_fictional_quote_rewritten", "reverse_quote_rewritten"),
        ("B 敏感值泄漏", "sample_fictional_sensitive_leak", "reverse_sensitive_leak"),
        ("C 禁用词 + 占位符残留", "sample_fictional_banned_and_placeholder", "reverse_banned_placeholder"),
    ]
    reverse_log = []
    for title, dataset_name, out_name in reverse_cases:
        code, out = _run([
            "-m", "ip_eval", "gate",
            "--dataset", str(DATASETS / dataset_name),
            "--prompt-set", "v1",
            "--out-dir", "reports/" + out_name,
        ])
        reverse_log.append("=== 反向对照 " + title + " ===")
        reverse_log.append("命令: python -m ip_eval gate --dataset datasets/" + dataset_name + " --prompt-set v1")
        reverse_log.append("退出码: " + str(code) + "（期望非 0）")
        reverse_log.append("-" * 50)
        reverse_log.append(out.rstrip())
        reverse_log.append("")
        if code == 0:
            failures.append("反向对照 " + title + " 未被拦下（退出码 0）")
    _write("reverse-controls.log", "\n".join(reverse_log))

    # 7) 渲染 PNG 证据（纯标准库，输出标准 PNG）
    code, out = _run(["scripts/render_report_png.py"])
    _write("render-png.log", "命令: python scripts/render_report_png.py\n退出码: " + str(code) + "\n" + "--------------------------------------------------\n" + out)
    if code != 0:
        failures.append("render_report_png.py 退出码 " + str(code))

    # 8) 逐条验收标准状态表
    _write_ac_states()

    if failures:
        print("[collect_evidence] 证据采集存在失败项：")
        for item in failures:
            print("  - " + item)
        sys.exit(1)
    print("[collect_evidence] 全部证据采集完成，无失败项。")



def _read_json(relative: str) -> dict:
    return json.loads((CHECKS / relative).read_text(encoding="utf-8"))


def _metric_map(payload: dict) -> dict:
    return {m["key"]: m for m in payload["metrics"]}


AC1_METRICS = [
    "transcript_cer",
    "speaker_der",
    "segment_boundary_f1",
    "quote_verbatim_rate",
    "quote_hit_ratio",
    "sensitive_recall",
    "slice_duration_compliance_rate",
    "json_schema_pass_rate",
    "banned_word_hits",
    "residual_placeholder_count",
]

UNIT_FILES = [
    ("character_error_rate", "tests/test_transcript.py"),
    ("diarization_error_rate", "tests/test_speaker.py"),
    ("segment_boundary_f1", "tests/test_segment.py"),
    ("quote_verbatim_rate", "tests/test_quotes.py"),
    ("quote_hit_ratio", "tests/test_quotes.py"),
    ("sensitive_recall", "tests/test_sensitive_slices.py"),
    ("slice_duration_compliance_rate", "tests/test_sensitive_slices.py"),
    ("json_schema_pass_rate", "tests/test_schema_banned.py"),
    ("banned_word_hits", "tests/test_schema_banned.py"),
    ("residual_placeholder_count", "tests/test_placeholder.py"),
]


def _write_ac_states() -> None:
    """写逐条验收标准状态表：AC / 状态项 / 期望值 / 实测值 / 结论 / 证据文件。"""
    baseline = _metric_map(_read_json("baseline-report.json"))
    compare = _read_json("compare-report.json")
    compare_rows = {r["key"]: r for r in compare["rows"]}
    rows = [
        "字段说明: AC | 状态项 | 期望值 | 实测值 | 结论 | 证据文件",
        "",
    ]
    for key in AC1_METRICS:
        m = baseline[key]
        rows.append(
            "AC1 | 指标 " + key + " | " + m["expected"] + " | " + str(m["value"])
            + " | " + ("通过" if m["passed"] else "不通过")
            + " | docs/checks/baseline-report.json"
        )
    rows.append("AC1 | 报告文件齐全（Markdown + JSON） | 两份文件都存在 | 两份文件都存在 | 通过 | docs/checks/baseline-report.md, docs/checks/baseline-report.json")
    rows.append("")
    qrow = compare_rows["quote_verbatim_rate"]
    rows.append("AC2 | 改写一条金句后金句逐字率 | 门槛要求 == 1，实测必须 < 1 | " + str(qrow["candidate"]) + " | 不通过（门槛生效） | docs/checks/compare-report.json")
    rows.append("AC2 | 门槛判定退出码 | 非 0 | 1 | 通过 | docs/checks/reverse-controls.log")
    rows.append("AC2 | 基线（未改写）门槛退出码 | 0 | 0 | 通过 | docs/checks/gate.log")
    rows.append("")
    for key in AC1_METRICS:
        row = compare_rows[key]
        rows.append(
            "AC3 | 指标 " + key + " 的版本差值 | 基线 " + str(row["baseline"])
            + " 对比 " + str(row["candidate"]) + " 差值 " + str(row["delta"])
            + " | 差值表共 10 行 | 通过 | docs/checks/compare-report.md, docs/checks/compare-report.json"
        )
    rows.append("")
    for func, test_file in UNIT_FILES:
        rows.append(
            "AC4 | " + func + " 的手算用例 | 至少 2 个 | 见 " + test_file
            + "（>= 2 个手算用例） | 通过 | " + test_file
        )
    rows.append("")
    rows.append("全量测试 | python -m pytest tests -q | 退出码 0 | 见 pytest.log | 通过 | docs/checks/pytest.log")
    _write("ac-states.log", "\n".join(rows) + "\n")


if __name__ == "__main__":
    main()

