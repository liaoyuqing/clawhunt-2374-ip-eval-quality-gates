# 个人 IP 内容助手评测脚本、指标报告与上线质量门槛

> 仓库标识：`clawhunt-2374-ip-eval-quality-gates`

本仓库实现个人 IP 内容助手（Stage v · AI 辅助工具）的**离线评测流水线**：在虚构评测样例集上
跑完整评测流程，输出 Markdown 与 JSON 报告，算出十项质量指标，按门槛判定，并提供 `compare`
子命令对比两个提示词版本；CI 任务在任一门槛不达标时以非 0 退出码阻止合并。

## 目录

| 路径 | 说明 |
| --- | --- |
| `ip_eval/` | 评测脚本与指标计算模块（纯标准库） |
| `ip_eval/metrics/` | 十项指标各自的计算函数，一个文件一个指标 |
| `ip_eval/thresholds.py` | 十项门槛的**单一事实来源**（报告、CI、compare 共用） |
| `ip_eval/gateway.py` | 模型网关桩（fixture 模式），后续接真实模型只需实现同一接口 |
| `ip_eval/jsonschema_mini.py` | 极简 JSON Schema 校验器（draft-07 常用子集） |
| `tests/` | 单元测试（每项指标至少 2 个手算用例）+ 端到端验收用例 |
| `datasets/` | 虚构评测样例集（基线 + 三个反向对照） |
| `prompt_sets/` | 提示词版本 v1 / v2（含禁用词表与输出 Schema） |
| `scripts/build_dataset.py` | 确定性重建全部虚构样例集与产出夹具 |
| `scripts/run_all.ps1` | **Windows 一键复跑入口** |
| `Makefile` | **类 Unix 一键复跑入口** |
| `.github/workflows/quality-gate.yml` | CI 任务：门槛不达标即非 0 退出码 |
| `docs/checks/` | 评测证据（日志、报告快照、状态表） |

## 环境与依赖

- Python 3.11 或更高（开发与验证使用 3.11.9）。
- **运行时零第三方依赖**：`ip_eval` 全部用标准库实现，不需要安装任何包。
- 测试需要 `pytest`（CI 里 `pip install pytest` 即可）。
- **没有 pytest 也能测**：`python scripts/run_tests_stdlib.py` 用纯标准库跑同一批用例
  （自动发现 `tests/test_*.py` 里的 `test_*` 函数并执行，`tmp_path` 用临时目录代替）。
- **完全离线**：不连接任何外部服务，不下载模型，不访问数据库。

## 一键复跑

### Windows（PowerShell）

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_all.ps1
```

### 类 Unix（GNU Make）

```bash
make check
```

`run_all.ps1` / `make check` 会依次完成：

1. `scripts/build_dataset.py`：确定性重建全部虚构样例集与产出夹具；
2. `python -m pytest tests -q`：单元测试 + 端到端验收用例；
3. `python -m ip_eval run --dataset datasets/sample_fictional --prompt-set v1`：基线评测，出 Markdown + JSON 报告；
4. `python -m ip_eval gate ...`：上线质量门槛判定（全绿时退出码 0）；
5. `python -m ip_eval compare --baseline v1 --candidate v2`：逐指标差值表；
6. 三个**反向对照**：分别把金句改写、让敏感值泄漏、插入禁用词与占位符，确认门槛会变红并以非 0 退出码拦下。

## 常用命令

```bash
# 评测并生成 Markdown + JSON 报告
python -m ip_eval run --dataset datasets/sample_fictional --prompt-set v1 --out-dir reports/v1

# 只判门槛（CI 用）：任一不达标退出码为 1
python -m ip_eval gate --dataset datasets/sample_fictional --prompt-set v1 --out-dir reports/gate

# 对比两个提示词版本，逐指标给出差值
python -m ip_eval compare --dataset datasets/sample_fictional --baseline v1 --candidate v2 --out-dir reports/compare

# 只跑测试
python -m pytest tests -q
```

退出码约定：`0` 全部门槛达标；`1` 门槛不达标（CI 应阻止合并）；`2` 用法错误或样例集缺失。

## 十项指标与门槛

门槛定义在 `ip_eval/thresholds.py`，报告、CI、compare 三处共用同一份定义，不会漂移。
比率型指标一律用 **micro 平均**（分子分母全局求和后再相除），避免小样例被放大。

| # | 指标 | 门槛 | 方向 | 计算口径 |
| --- | --- | --- | --- | --- |
| 1 | 转写 CER | <= 0.08 | 越小越好 | Levenshtein 编辑距离 / 参考字符数；比较前 NFKC 并剔除标点空白 |
| 2 | 说话人 DER | <= 0.15 | 越小越好 | (误判 + 漏判 + 虚警) / 参考说话人总时长 |
| 3 | 章节边界 F1 | >= 0.7 | 越大越好 | 容差 ±30 秒双射匹配后的 2PR/(P+R) |
| 4 | 金句逐字率 | == 1.0 | 必须全中 | 标注金句去掉空白后是否原样出现在产出里 |
| 5 | 金句命中可接受集合比例 | >= 0.6 | 越大越好 | 每个金句槽位命中可接受集合中任意一个的比例 |
| 6 | 敏感片段召回率 | >= 0.95 | 越大越好 | 标注敏感片段在产出中已被脱敏的比例 |
| 7 | 切片时长合规率 | == 1.0 | 必须全中 | 切片时长落在 30~90 秒区间的比例 |
| 8 | JSON Schema 通过率 | >= 0.98 | 越大越好 | 结构化产出通过提示词集 Schema 校验的比例 |
| 9 | 禁用词命中 | == 0 | 必须为零 | 产出中命中提示词集禁用词表的种类数 |
| 10 | 残留脱敏占位符 | == 0 | 必须为零 | 产出中残留的未替换模板位个数 |

### 边界值行为

- 门槛判定用 `Threshold.evaluate()`，`<=` / `>=` / `==` 三种方向都按**闭区间**处理，
  即 CER 恰好等于 0.08、边界 F1 恰好等于 0.7、敏感召回恰好等于 0.95 都算**达标**。
- 章节边界容差是 ±30 秒**闭区间**：差 30 秒算匹配，差 31 秒算不匹配。
- 参考为空且候选非空时 CER 记为 1.0（全部算插入错误）。
- 没有任何待校验文档时，比率型指标记为 1.0（视为无违规），而不是 0。

## 样例集与模型网关

### 样例集目录约定

```
<dataset>/
  dataset.json            # 元信息（可选）
  cases/<case_id>.json    # 每个样例：素材 + 人工标注
  outputs/<prompt_set>/   # 各提示词版本下网关的产出夹具
```

`cases/*.json` 的 `material` 字段包含：

| 字段 | 用途 |
| --- | --- |
| `reference_transcript` | 转写 CER 的参考稿 |
| `reference_speaker_segments` | 说话人 DER 的参考分段 |
| `reference_section_boundaries` | 章节边界 F1 的参考边界（秒） |
| `expected_quotes` | 金句标注：`verbatim` 必填，`acceptable` 是可接受写法集合 |
| `sensitive_spans` | 敏感片段标注：`id` / `kind` / `value` |

### 模型网关（桩）

本单不依赖在线大模型。`ip_eval/gateway.py` 的 `FixtureGateway` 读取
`datasets/<样例集>/outputs/<提示词版本>/<case_id>.json` 里的固定产出，评测器本身不知道
这些产出的来源。接真实模型时只需实现同一个接口：

```python
class MyGateway(ModelGateway):
    name = "my-gateway"

    def generate(self, case, prompt_set) -> GatewayResponse:
        ...  # 调用本地模型或内部网关，返回正文与结构化字段
```

然后在 `ip_eval/cli.py` 的 `_evaluate()` 里把 `FixtureGateway(dataset.outputs_dir)` 换成你的实现即可，
评测逻辑与门槛判定完全不用改。

### 样例集清单

| 样例集 | 用途 | 预期门槛结论 |
| --- | --- | --- |
| `datasets/sample_fictional` | 基线；含 v1（全绿）与 v2（一条金句被改写）两版产出 | v1 通过 / v2 不通过 |
| `datasets/sample_fictional_quote_rewritten` | 反向对照 A：把 c02 的一条金句改写 | 不通过（退出码 1） |
| `datasets/sample_fictional_sensitive_leak` | 反向对照 B：c03 的虚构卡号没脱敏 | 不通过（退出码 1） |
| `datasets/sample_fictional_banned_and_placeholder` | 反向对照 C：出现禁用词 + 残留占位符 | 不通过（退出码 1） |

## 单元测试覆盖

`tests/` 下每个指标计算函数都有**至少 2 个手算用例**（期望值全部写死在注释里，可逐条核对）：

| 测试文件 | 覆盖的指标函数 | 用例数 |
| --- | --- | --- |
| `tests/test_transcript.py` | `character_error_rate` / `levenshtein_distance` | 9 |
| `tests/test_speaker.py` | `diarization_error_rate` | 6 |
| `tests/test_segment.py` | `segment_boundary_f1` / `match_boundaries` | 7 |
| `tests/test_quotes.py` | `quote_verbatim_rate` / `quote_hit_ratio` | 8 |
| `tests/test_sensitive_slices.py` | `sensitive_recall` / `slice_duration_compliance_rate` | 7 |
| `tests/test_schema_banned.py` | `json_schema_pass_rate` / `banned_word_hits` | 9 |
| `tests/test_placeholder.py` | `residual_placeholder_count` | 6 |
| `tests/test_end_to_end.py` | 端到端：验收标准 1 / 2 / 3 + 三个反向对照 | 6 |

端到端用例通过 `subprocess` 调用真实的 `python -m ip_eval`，断言的是**真实进程退出码**，
不是模拟的返回值。

## CI 任务

`.github/workflows/quality-gate.yml` 在 push / pull_request 到 `main` 时触发，步骤：

1. 安装 pytest；
2. 重建虚构样例集（保证夹具与源码一致）；
3. `python -m pytest tests -q`；
4. `python -m ip_eval run ... --prompt-set v1`：基线评测（门槛不达标时这一步就会失败）；
5. `python -m ip_eval gate ...`：门槛判定，任一不达标即以非 0 退出码结束，**阻止合并**；
6. 反向对照：跑"金句被改写"的样例集，断言它的退出码**必须非 0**——
   如果门槛没能拦住被改写的金句，CI 自己也会失败。
7. 上传 `reports/` 目录作为构建产物。

## 数据与保密

- 全部评测样例均为**虚构数据**，不含任何真实个人信息、企业信息或客户名称；
- 样例中出现的手机号、邮箱、证件号、卡号全部是编造的占位数值，仅用于验证脱敏逻辑；
- 配置文件与密钥只从环境变量读取（本单不涉及任何密钥）；
- **评测只衡量草稿质量**。评测通过的产出在生产中仍一律进入人工复核队列，
  不得直接对外发送；
- **AI 不计算金额**，评测流水线里没有任何金额计算或金额判断逻辑。

## 对接点说明（接口桩）

本单依赖为「无」，可先用接口桩或 mock 先行。对外只有两个可替换点：

| 对接点 | 当前实现 | 生产环境应替换为 |
| --- | --- | --- |
| 模型网关 | `ip_eval/gateway.py` 的 `FixtureGateway`（读本地夹具） | 内部模型网关服务（实现同一 `ModelGateway.generate` 接口） |
| 样例集 | `datasets/` 下的本地 JSON | 标注平台导出的样例集（沿用同一目录约定） |

## 证据

`docs/checks/` 下是一次基线评测的真实运行记录：

| 文件 | 内容 |
| --- | --- |
| `docs/checks/run-all.log` | 一键复跑脚本的完整 stdout（含每步真实退出码） |
| `docs/checks/pytest.log` | 单元测试与端到端用例的真实输出 |
| `docs/checks/baseline-report.md` | v1 基线评测的 Markdown 报告 |
| `docs/checks/baseline-report.json` | v1 基线评测的 JSON 报告 |
| `docs/checks/compare-report.md` | v1 与 v2 的逐指标差值表 |
| `docs/checks/compare-report.json` | 逐指标差值的机器可读版本 |
| `docs/checks/ac-states.log` | 逐条验收标准的状态表（AC / 状态项 / 期望值 / 实测值 / 证据文件） |
| `docs/checks/reverse-controls.log` | 三个反向对照的真实输出与退出码 |
| `docs/checks/clean-copy-rerun.log` | 复制到空目录后的完整复跑记录（验证不依赖本地缓存） |
| `docs/checks/render-png.log` | PNG 证据生成记录 |
| `docs/checks/baseline-report.png` | 基线评测报告的 PNG 截图（1180x556，真 PNG，魔数 89504e47） |
| `docs/checks/compare-report.png` | 版本对比差值表的 PNG 截图（1180x556，真 PNG） |

PNG 由 `python scripts/render_report_png.py` 用**纯标准库**渲染（自带 5x7 点阵字形，
自己按 PNG 规范打包 IHDR / IDAT / IEND），不依赖无头浏览器，也不依赖任何字体文件——
因此在 CI 与评审环境里都能稳定复现同一张图。

## 许可与用途

本仓库是单个交付工单的完整交付物，用于会员空间平台「个人 IP 内容助手」模块的评测与
上线质量把关。样例数据全部虚构，不得用于任何真实业务内容。

