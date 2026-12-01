# 本轮项目已收尾（2026-12-01）

按用户指令结束本轮开发，交付范围为**十只预选股票的量价因子研究原型与已知缺口**。不等于全市场实证、真实执行验收、正式统计推断或盈利证明。用户免除本轮新增收尾文档的A评审，不伪记双方复核。

- [交付报告](reports/B_RESEARCH_DELIVERY_20261130.md)：研究设计、全部四因子描述结果、两张图、贡献与九项限制。
- [阅读与演示指南](docs/B_RESEARCH_DEMO_GUIDE.md)：阅读顺序、五分钟演示与根目录运行方法。
- [复现记录](reports/B_WEEK4_REPRO_20261110.md)：固定提交、环境、输入和验证边界。
- [当前协作板](docs/COLLAB_BOARD.md)：历史进度与最终范围说明。

交付报告PR #57已合并。PR #52由本轮交付及收尾说明取代，关闭不表示旧方案已逐项评审或取证已完成。登记邮件作为可选后续，仍未发送、未取得摘录；不再作为本轮完成的前置。未解决项移为未来工作：40个买卖方向unknown、权益覆盖unverified、四条月末缺价、样本长度不足及相关股本事件。真实执行与正式推断仍blocked；2025和扩样闸门仍关闭。恢复这些研究须另定范围，不自动继续。

本轮收尾仅整理文档，未计算新业绩、未修改配置或价格。既有测试证据为B本机103项通过及A历史复跑记录；本次未重新测试，不宣称最新main干净重建。原始行情与密钥不入仓库。仓库保留用于学习和复现，未归档、未删除、未对外发布。

---

# A股市值效应实证研究

第一周：A 数据试取与流程面板、B 离线教学回测均已合入 main；A 已给出复盘 OK
（见 docs/WEEK1_REVIEW.md）。十股样本的 §4.2 六项已过关：试点面板 40 行
`eligible=true`，2018–2025 与 2026-01 日线已审计。全市场研究不放行，
`final_test_released` 仍是 false。A 于 2026-11-03 记录已看过真实 2025 分组表现，接触不等于解封。没有全市场回测结论。
A/B 现在谁该做什么，看 docs/COLLAB_BOARD.md。十股 2018–2024 研究评价见 reports/W2-panel-eval-2018-2024/REPORT.md，`final_test_released` 仍是 false。

目标共享仓库是 https://github.com/ouyangzhuowu-afk/Quant 。
共同约定见根目录 [AGENTS.md](AGENTS.md)；A/B 角色补充见
[docs/AGENT_ROLE_A.md](docs/AGENT_ROLE_A.md)、[docs/AGENT_ROLE_B.md](docs/AGENT_ROLE_B.md)
（已由 PR #2 合入 main）。本仓库为共享单仓：先读共同约定与现有文件，
保留他人工作，不另建独立项目；真实行情与缓存不提交 Git。

## 环境与安装

双方统一 **Python 3.12.x（64 位）**。本次实际 Linux 环境为 3.12.14；
两人尽量使用同一补丁版本，并分别保留环境检查 JSON。
AKShare 官方当前支持 Python 3.11 及以上，推荐 3.13；本项目选用本次实际
验证的 3.12 系列，不宣称选择的是最新版本。P03 已在独立环境安装并验证
AKShare 1.19.1，行情依赖单独冻结在 requirements-data.txt，不改 P01 核心锁。

所有命令从共享仓库根目录运行，不依赖激活环境，不修改全局 Python。

Windows PowerShell（`py -3.12` 指向已安装的 64 位 Python）：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-data.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/check_env.py --output reports/local/environment.json
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

macOS / Linux（`python3.12` 指向已安装的 64 位 Python）：

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-data.txt
.venv/bin/python -m pip check
.venv/bin/python scripts/check_env.py --output reports/local/environment.json
.venv/bin/python -m unittest discover -s tests -v
```

若指定解释器不存在，先从 [Python 官方入口](https://www.python.org/downloads/)
安装 64 位 Python 3.12 或用现有环境管理器选择该版本，然后重跑。
不要把 `.venv` 发给另一人；另一人用依赖文件自行重建。

成功应看到 `pip check` 无依赖冲突、环境检查 `status` 为 `PASS`、
测试结果 `OK`。检查脚本输出每个依赖的要求版本与实际版本、解释器路径、
系统信息和核心库导入路径；失败返回非零退出码。

若报告核心库导入失败或子进程崩溃，先检查安装是否完整，在本项目环境内
重新安装依赖后再次检查，不改全局环境。本次发生过 NumPy 文件不完整，
同版本重装后已核对原生文件摘要并通过；详情见 reports/P01_DELIVERY.md。

## 目录职责

| 路径 | 用途与负责人 |
| --- | --- |
| `src/ashare_size/data` | A：下载、缓存、清洗和字段审计 |
| `src/ashare_size/factors` | A：历史市值与因子面板 |
| `src/ashare_size/backtest` | B：分组研究与交易执行 |
| `src/ashare_size/stats` | B：IC、回归和推断 |
| `scripts` | 环境检查、P03 试取、P05 固定样本下载与离线面板 |
| `tests/fixtures` | 明确标记的教学数据；目前为空 |
| `data/raw`、`data/processed`、`data/cache` | 本地市场数据，Git 忽略 |
| `docs` | 数据字典、研究规则、审计与交接 |
| `reports/local` | 各自环境检查记录，Git 忽略 |

## 当前公共接口

月度表字段由 `docs/monthly_panel_header.csv` 冻结。
该 CSV **只有表头**，不是可交给回测的真实面板。
P05 的真实流程面板位于 data/processed/P05-20261010T015927Z-59788f32/monthly_panel.csv；
全部状态为 unknown，只可做数据流程核验。
含义、单位、未知状态和读取方式见 [DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md)。
研究约束见 [RESEARCH_PROTOCOL.md](docs/RESEARCH_PROTOCOL.md)。
第一周复盘与数据路线见 [WEEK1_REVIEW.md](docs/WEEK1_REVIEW.md)。
状态与公司行动核验见 [P06_RUNBOOK.md](docs/P06_RUNBOOK.md)。
下一阶段见 [HANDOFF_A_TO_B.md](docs/HANDOFF_A_TO_B.md)。

## P03 真实试取

名单在下载前固定为官方示例中的 000001、000002、603777；范围固定为
2017-12-01 至 2018-03-31。这是流程开发样本，不代表全市场。

```bash
.venv/bin/python scripts/pilot_data.py
```

证据见 [docs/DATA_AUDIT.md](docs/DATA_AUDIT.md) 与 `reports/P03_*`。

## P05 月度面板

```bash
.venv/bin/python scripts/collect_panel_data.py
.venv/bin/python scripts/build_panel.py --snapshot P05-<id>
```

详见 [docs/P05_RUNBOOK.md](docs/P05_RUNBOOK.md)。

## B 教学 demo

```bash
.venv/bin/python scripts/demo.py
```

详见 [docs/B_WEEK1_RUNBOOK.md](docs/B_WEEK1_RUNBOOK.md)。
