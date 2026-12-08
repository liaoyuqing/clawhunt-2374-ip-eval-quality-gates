# 一键复跑入口（Windows PowerShell）。
#
#   powershell -ExecutionPolicy Bypass -File scripts/run_all.ps1
#
# 参数：
#   -Python "python"   指定 python 解释器（默认用 PATH 里的 python）
#   -SkipTests         跳过单元测试
#
# 全部离线运行，不访问任何外部服务。

param(
    [string]$Python = "python",
    [switch]$SkipTests
)

$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

function Invoke-Step {
    param(
        [string]$Name,
        [string[]]$Arguments,
        [int]$ExpectExit = 0
    )
    Write-Host ""
    Write-Host ("=== " + $Name + " ===")
    $tool = [System.IO.Path]::GetFileName($Python)
    Write-Host ("命令: " + $tool + " " + ($Arguments -join " "));
    & $Python @Arguments
    $code = $LASTEXITCODE
    Write-Host ("退出码 = " + $code);
    if ($ExpectExit -eq 0) {
        if ($code -ne 0) {
            throw ("步骤失败（期望 0，实际 " + $code + "）：" + $Name)
        }
    } else {
        if ($code -eq 0) {
            throw ("步骤未按预期失败（期望非 0，实际 0）：" + $Name)
        }
        Write-Host ("符合预期：该项门槛把不达标的产出拦下了。");
    }
}

Invoke-Step -Name "重建虚构样例集" -Arguments @("scripts/build_dataset.py")

if (-not $SkipTests) {
    Invoke-Step -Name "单元测试与端到端用例" -Arguments @("-m", "pytest", "tests", "-q")
}

Invoke-Step -Name "基线评测（提示词版本 v1）" -Arguments @(
    "-m", "ip_eval", "run",
    "--dataset", "datasets/sample_fictional",
    "--prompt-set", "v1",
    "--out-dir", "reports/v1")

Invoke-Step -Name "上线质量门槛判定（任一不达标即非 0 退出码）" -Arguments @(
    "-m", "ip_eval", "gate",
    "--dataset", "datasets/sample_fictional",
    "--prompt-set", "v1",
    "--out-dir", "reports/gate")

Invoke-Step -Name "提示词版本对比（compare 逐指标差值表）" -Arguments @(
    "-m", "ip_eval", "compare",
    "--dataset", "datasets/sample_fictional",
    "--baseline", "v1",
    "--candidate", "v2",
    "--out-dir", "reports/compare")

Invoke-Step -Name "反向对照 A：金句被改写" -ExpectExit 1 -Arguments @(
    "-m", "ip_eval", "gate",
    "--dataset", "datasets/sample_fictional_quote_rewritten",
    "--prompt-set", "v1",
    "--out-dir", "reports/reverse_quote_rewritten")

Invoke-Step -Name "反向对照 B：敏感值泄漏" -ExpectExit 1 -Arguments @(
    "-m", "ip_eval", "gate",
    "--dataset", "datasets/sample_fictional_sensitive_leak",
    "--prompt-set", "v1",
    "--out-dir", "reports/reverse_sensitive_leak")

Invoke-Step -Name "反向对照 C：禁用词 + 占位符残留" -ExpectExit 1 -Arguments @(
    "-m", "ip_eval", "gate",
    "--dataset", "datasets/sample_fictional_banned_and_placeholder",
    "--prompt-set", "v1",
    "--out-dir", "reports/reverse_banned_placeholder")

Write-Host ""
Write-Host "全部检查完成：单元测试 + 基线评测 + 门槛判定 + 版本对比 + 三个反向对照。";
Write-Host "报告输出在 reports/ 目录。";

