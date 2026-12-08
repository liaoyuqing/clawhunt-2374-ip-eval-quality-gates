# 一键复跑入口。
#
#   make check     跑全部（重建样例集 -> 单元测试 -> 基线评测 -> 门槛判定 -> compare -> 反向对照）
#   make test      只跑单元测试与端到端用例
#   make run       只跑基线评测（v1）并出报告
#   make gate      只跑门槛判定（不达标即非 0 退出码）
#   make compare   对比 v1 与 v2，输出逐指标差值表
#   make reverse   跑三个反向对照，确认门槛会变红
#   make clean     清掉生成的报告与缓存

PYTHON ?= python

.PHONY: check test run gate compare reverse dataset clean help

help:
	@echo "可用目标：check test run gate compare reverse dataset clean"

dataset:
	$(PYTHON) scripts/build_dataset.py

test: dataset
	$(PYTHON) -m pytest tests -q

run: dataset
	$(PYTHON) -m ip_eval run --dataset datasets/sample_fictional --prompt-set v1 --out-dir reports/v1

gate: dataset
	$(PYTHON) -m ip_eval gate --dataset datasets/sample_fictional --prompt-set v1 --out-dir reports/gate

compare: dataset
	$(PYTHON) -m ip_eval compare --dataset datasets/sample_fictional --baseline v1 --candidate v2 --out-dir reports/compare

reverse: dataset
	@echo "=== 反向对照 A：金句被改写 ==="
	$(PYTHON) -m ip_eval gate --dataset datasets/sample_fictional_quote_rewritten --prompt-set v1 --out-dir reports/reverse_quote_rewritten; \
		echo "退出码 = $$?（期望非 0）"
	@echo "=== 反向对照 B：敏感值泄漏 ==="
	$(PYTHON) -m ip_eval gate --dataset datasets/sample_fictional_sensitive_leak --prompt-set v1 --out-dir reports/reverse_sensitive_leak; \
		echo "退出码 = $$?（期望非 0）"
	@echo "=== 反向对照 C：禁用词 + 占位符残留 ==="
	$(PYTHON) -m ip_eval gate --dataset datasets/sample_fictional_banned_and_placeholder --prompt-set v1 --out-dir reports/reverse_banned_placeholder; \
		echo "退出码 = $$?（期望非 0）"

check: dataset test run gate compare reverse
	@echo ""
	@echo "全部检查完成：单元测试 + 基线评测 + 门槛判定 + 版本对比 + 三个反向对照"

clean:
	rm -rf reports .pytest_cache
	find . -name "__pycache__" -type d -prune -exec rm -rf {} +

