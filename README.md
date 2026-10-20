# A股市值效应实证研究

第一周：A 数据试取与流程面板、B 离线教学回测均已合入 main；A 已给出复盘 OK
（见 docs/WEEK1_REVIEW.md）。真实面板仍全为 eligible=unknown，正式研究门槛未通过。
没有真实市场回测结论。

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
下一阶段见 [HANDOFF_A_TO_B.md](docs/HANDOFF_A_TO_B.md)。

## P03 真实试取

名单在下载前固定为官方示例中的 000001、000002、603777；范围固定为
2017-12-01 至 2018-03-31。这是流程开发样本，不代表全市场。
实际日志、字段覆盖和判断见 [DATA_AUDIT.md](docs/DATA_AUDIT.md)。
安装与运行命令见 [P03_RUNBOOK.md](docs/P03_RUNBOOK.md)，进度见
[PROGRESS.md](docs/PROGRESS.md)。原始返回保存在 data/raw，禁止上传到 Git。
试取包含失败时脚本返回非零退出码，但仍保留所有成功返回和逐项失败记录。
passed_checks 只代表程序字段检查通过，不代表已取得完整历史股票池。

## P05 月度面板

范围仍为 2017-12 至 2018-03，十股名单在请求前固定。实际完成 25 次请求，
24 项字段检查通过；沪市终止表返回公司代码重复，保留原始返回但不进入筛选。
月末截点取独立新浪日历，并与交易所休市公告核对；市值仅为 float。
完整命令、文件位置、边界检查与适用范围见 [P05_RUNBOOK.md](docs/P05_RUNBOOK.md)。
仅克隆源码不会取得原始快照；需运行下载，或使用附带快照的本地复现包。

## 协作顺序

A 导入后做 PR，B 阅读公共接口并按 P02 在自己的环境复现；确认后合并。
之后 A 进行 P03 小样本真实试取，B 按相同契约进行 P04 离线模拟。
P05 按原提示词保留未知状态，流程面板不代表正式研究放行。
任何接口变更先记录、由另一人复核，不修改对方模块。用户已授权每段完成后
推送任务分支；连接成功、读取仓库规则后执行，不自动合并。

## 官方依据（本次核验）

- [AKShare 安装指导](https://akshare.akfamily.xyz/installation.html)
- [Python 3.12 虚拟环境](https://docs.python.org/3.12/library/venv.html)
- [NumPy 2.3.5 支持范围](https://numpy.org/doc/stable/release/2.3.5-notes.html)
- [pandas 2.2.3 安装](https://pandas.pydata.org/pandas-docs/version/2.2.3/getting_started/install.html)
- [Matplotlib 3.10.8 依赖](https://matplotlib.org/3.10.8/install/dependencies.html)
