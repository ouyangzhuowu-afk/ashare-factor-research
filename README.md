# A 股量价因子十股研究原型

> **项目状态（2026-12-01 收尾）**：本轮开发已按有限范围收尾，交付范围为**十只预选股票的量价因子研究原型、离线教学闭环与已知数据缺口**。本仓库用于学习、复现与研究工程展示，**不代表全市场实证、真实成交验收、正式统计推断或盈利证明**。

## 核心入口

| 入口文档 | 内容说明 |
| --- | --- |
| [交付报告](reports/B_RESEARCH_DELIVERY_20261130.md) | 研究设计、四因子描述结果、两张图表、A/B 分工与九项必披露限制 |
| [阅读与演示指南](docs/B_RESEARCH_DEMO_GUIDE.md) | 建议阅读顺序、五分钟讲解提纲与根目录运行命令 |
| [新环境复现记录](reports/B_WEEK4_REPRO_20261110.md) | 固定提交 `e7d6e9f`、74 文件哈希清单与复现边界 |
| [协作状态板](docs/COLLAB_BOARD.md) | 当前最终状态、核心闸门与历史流水归档入口 |
| [共同约定](AGENTS.md) | A/B 协作规范、数据与时间红线、统一研究口径 |

## 研究设计与边界

- **研究信号**：短期反转（`reversal_20`）、中期动量（`momentum_120_20`）、低波动（`low_vol_20`），并以流通市值（`size_score_float`）作为对照。
- **样本与时期**：预选十股（含幸存者偏差，已披露）；时期按被预测收益月份划分为 2018–2021 开发、2022 验证、2023–2024 稳定性检验、2025 最终测试（保持关闭）。
- **闸门状态**：`GATE-2025`（`final_test_released=false`）与 `GATE-UNIVERSE`（全市场扩样）均保持关闭；A 的 2025 接触记录维持 `exposed`（接触不等于解封）。
- **未解决项（移入未来范围）**：开发期 4 条月末缺价（导致开发期四因子按规则整段 blocked）、首轮执行切片 40 项买卖方向 `unknown`、持有期权益覆盖 `unverified`、连续就绪样本长度低于 48 个月门槛。真实执行业绩与正式统计推断均按约定保留 `NA`，不补造、不绕过。

## 快速开始（纯离线复现）

双方统一 **Python 3.12.x（64 位）**。所有命令从仓库根目录运行，无需 API 密钥，不联网下载行情。

### 1. 安装核心离线依赖

Windows PowerShell：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/check_env.py --output reports/local/environment.json
```

macOS / Linux：

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python scripts/check_env.py --output reports/local/environment.json
```

> 如需运行联网数据采集脚本，请安装 `requirements-data.txt`（在 `requirements.txt` 基础上锁定 `akshare==1.19.1` 等采集依赖）。原始行情、缓存与凭据一律不提交 Git。

### 2. 一键离线验收与全部单元测试

Windows PowerShell：

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m ashare_size verify
```

macOS / Linux：

```bash
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v
PYTHONPATH=src .venv/bin/python -m ashare_size verify
```

`python -m ashare_size verify` 会自动串跑第一周教学回测、2018–2024 十股真实因子面板研究评价（与已提交摘要和 LF 归一化哈希逐项比对）以及逐季敏感性汇总，且不修改仓库内任何文件。也可单独运行四个离线演示脚本：`scripts/demo.py`、`scripts/demo_week2.py`、`scripts/demo_research.py`、`scripts/demo_delayed_execution.py`。

离线 GitHub Actions CI 工作流模板已准备在 [configs/github_actions_offline_ci.yml](configs/github_actions_offline_ci.yml)，移入 `.github/workflows/ci.yml` 即可在每次 Push / PR 自动校验依赖、环境契约、单元测试、离线教学演示与统一验收命令。

### 3. 重跑十股真实研究版评价（仅 2018–2024）

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_factor_panel.py
```

脚本基于已提交的 `reports/W2-factor-panel/factor_panel.csv`，自动剔除 2025 及之后收益月后再进入 `period_reader` 与 `evaluate_research`，共享摘要写入 `reports/W2-panel-eval-2018-2024/`，逐月明细写入 `reports/local/`（Git 忽略）。

## 仓库结构

| 路径 | 职责与说明 |
| --- | --- |
| `src/ashare_size/data` | A：历史 ST 简称链、公司行动除权与股本跳变审计、覆盖矩阵 |
| `src/ashare_size/factors` | A：交易日历滞后计算、四因子纯计算与月末资格筛选 |
| `src/ashare_size/backtest` | 时期隔离读取器、研究版评价流水线（`pipeline.py`）、五分组研究评价与教学现金成本账本 |
| `src/ashare_size/stats` | 描述统计与逐季剔除敏感性诊断模块（`sensitivity.py`） |
| `src/ashare_size/cli.py` | 统一离线命令行入口（`python -m ashare_size info / verify`） |
| `scripts/` | 环境检查、数据采集与审计、因子面板生成、离线教学演示与研究评价脚本 |
| `tests/` | 单元测试、教学固定样例（`tests/fixtures/`）与仓库卫生守卫测试 |
| `configs/` | 研究时间切分配置（`research_periods.json`）与冻结草案记录（`b_freeze_record.json`） |
| `docs/` | 数据字典、研究协议、运行手册、协作状态板及历史归档（`docs/archive/`） |
| `reports/` | 审计摘要、因子面板、研究评价报告与交付图表（`reports/local/` 为本地忽略目录） |
| `data/` | 本地原始行情、缓存与过程文件目录（Git 忽略，仅保留 `.gitkeep`） |
| `pyproject.toml` | 标准 `src` 布局打包元数据（`ashare-size`） |
| `configs/github_actions_offline_ci.yml` | 纯离线单元测试与模拟演示 GitHub Actions CI 模板 |

## 延伸规范文档

- [数据字典（月度面板与因子面板字段定义）](docs/DATA_DICTIONARY.md)
- [研究协议（范围、数据门槛与分组口径）](docs/RESEARCH_PROTOCOL.md)
- [研究时间切分说明](docs/RESEARCH_TIME_SPLIT.md)
- [十股因子面板说明](docs/FACTOR_PANEL.md)
- [角色约定 A](docs/AGENT_ROLE_A.md) · [角色约定 B](docs/AGENT_ROLE_B.md)
