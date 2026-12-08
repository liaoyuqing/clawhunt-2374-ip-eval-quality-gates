"""端到端用例：对应验收标准 1 / 2 / 3。

跑法：python -m pytest tests -q

注意：这些用例直接调用命令行入口（subprocess），验证的是真实退出码，
不是模拟的断言。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATASETS = REPO_ROOT / "datasets"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "ip_eval", *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def test_ac1_run_produces_markdown_and_json_with_ten_metrics(tmp_path):
    # 验收标准 1：跑一次评测，产出 Markdown 与 JSON 报告，10 项指标齐全
    out_dir = tmp_path / "reports"
    result = _run(
        "run",
        "--dataset", str(DATASETS / "sample_fictional"),
        "--prompt-set", "v1",
        "--out-dir", str(out_dir),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    md_path = out_dir / "report.md"
    json_path = out_dir / "report.json"
    assert md_path.is_file()
    assert json_path.is_file()
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert len(payload["metrics"]) == 10
    keys = [m["key"] for m in payload["metrics"]]
    assert keys == [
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
    assert payload["all_passed"] is True
    markdown = md_path.read_text(encoding="utf-8")
    assert "十项指标总表" in markdown
    assert "虚构数据" in markdown
    assert "复核队列" in markdown


def test_ac2_rewritten_quote_makes_gate_exit_nonzero(tmp_path):
    # 验收标准 2：人为把一条金句改写后，逐字率 < 100%，CI 退出码非 0
    out_dir = tmp_path / "gate"
    result = _run(
        "gate",
        "--dataset", str(DATASETS / "sample_fictional_quote_rewritten"),
        "--prompt-set", "v1",
        "--out-dir", str(out_dir),
    )
    assert result.returncode != 0
    assert result.returncode == 1
    payload = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    verbatim = next(m for m in payload["metrics"] if m["key"] == "quote_verbatim_rate")
    assert verbatim["value"] < 1.0
    assert verbatim["passed"] is False
    assert payload["all_passed"] is False
    assert "quote_verbatim_rate" in result.stdout


def test_ac2_baseline_gate_exit_zero(tmp_path):
    # 对照：未改写的基线样例集，门槛退出码必须是 0
    out_dir = tmp_path / "gate_ok"
    result = _run(
        "gate",
        "--dataset", str(DATASETS / "sample_fictional"),
        "--prompt-set", "v1",
        "--out-dir", str(out_dir),
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_ac3_compare_outputs_per_metric_delta_table(tmp_path):
    # 验收标准 3：compare 子命令对两个提示词版本输出逐指标差值表
    out_dir = tmp_path / "compare"
    result = _run(
        "compare",
        "--dataset", str(DATASETS / "sample_fictional"),
        "--baseline", "v1",
        "--candidate", "v2",
        "--out-dir", str(out_dir),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    md_path = out_dir / "compare.md"
    assert md_path.is_file()
    markdown = md_path.read_text(encoding="utf-8")
    assert "逐指标差值表" in markdown
    assert "quote_verbatim_rate" not in markdown  # 表里用中文指标名
    assert "金句逐字率" in markdown
    assert "差值" in markdown
    payload = json.loads((out_dir / "compare.json").read_text(encoding="utf-8"))
    assert len(payload["rows"]) == 10
    row = next(r for r in payload["rows"] if r["key"] == "quote_verbatim_rate")
    assert row["baseline"] == 1.0
    assert row["candidate"] < 1.0
    assert row["delta"] < 0
    assert row["baseline_passed"] is True
    assert row["candidate_passed"] is False


def test_sensitive_leak_case_fails_gate(tmp_path):
    # 反向对照：敏感值泄漏时敏感召回率不达标，退出码非 0
    out_dir = tmp_path / "gate_leak"
    result = _run(
        "gate",
        "--dataset", str(DATASETS / "sample_fictional_sensitive_leak"),
        "--prompt-set", "v1",
        "--out-dir", str(out_dir),
    )
    assert result.returncode == 1
    payload = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    recall = next(m for m in payload["metrics"] if m["key"] == "sensitive_recall")
    assert recall["value"] < 0.95
    assert recall["passed"] is False


def test_banned_and_placeholder_case_fails_gate(tmp_path):
    # 反向对照：出现禁用词与残留占位符时，退出码非 0
    out_dir = tmp_path / "gate_dirty"
    result = _run(
        "gate",
        "--dataset", str(DATASETS / "sample_fictional_banned_and_placeholder"),
        "--prompt-set", "v1",
        "--out-dir", str(out_dir),
    )
    assert result.returncode == 1
    payload = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    banned = next(m for m in payload["metrics"] if m["key"] == "banned_word_hits")
    placeholder = next(m for m in payload["metrics"] if m["key"] == "residual_placeholder_count")
    assert banned["value"] > 0
    assert placeholder["value"] > 0

