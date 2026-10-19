# P01 本地交付记录

A（数据负责人）的环境、目录和数据契约已在本会话完成并验证。
仓库协作验收尚待：未提供共享仓库或本地克隆，未创建 Git 仓库、分支、
提交或 PR；B 尚未在自己的环境复现。

## 修改文件

| 文件/目录 | 本次内容 |
| --- | --- |
| README.md | 安装、目录职责、协作顺序及 Windows/macOS/Linux 命令 |
| requirements.txt、.python-version | Python 3.12 系列与精确依赖版本 |
| .gitignore | 忽略环境、市场数据、缓存、凭据和临时文件 |
| src/ashare_size/{data,factors,backtest,stats} | 包目录和职责标注，没有实现回测 |
| scripts/check_env.py | 实际解释器、版本、依赖、核心导入与 JSON 检查记录 |
| tests/test_bootstrap.py | 离线环境与接口检查 |
| tests/fixtures/README.md | 模拟数据标记约束，无行情样本 |
| docs/DATA_DICTIONARY.md | 月度字段、单位、主键、时间和未知状态 |
| docs/monthly_panel_header.csv | 只有表头的接口模板 |
| docs/RESEARCH_PROTOCOL.md | 研究范围、时点、数据门槛和后续关口 |
| docs/DATA_AUDIT.md | 明确哪些真实数据尚未取得 |
| docs/HANDOFF_A_TO_B.md | B 的复现步骤、接口与 A 下一阶段 |
| data/{raw,processed,cache}、reports/local | 空目录占位 |
| reports/environment_P01.json | 本次真实环境检查结果 |
| reports/checks_P01.txt、reports/verification_P01.json | 测试与独立核对证据 |

## 已运行结果

Linux、Python 3.12.14、64 位，解释器位于项目 .venv。
基础库 numpy=2.3.5、pandas=2.2.3、matplotlib=3.10.8 实际导入成功。
固定全部必需依赖，共 14 个；pip check 返回 No broken requirements found。
环境检查 status=PASS；6 个测试方法通过，包含 20 种运行环境组合的枚举。
只有 Python 3.12、64 位、虚拟环境这一目标组合通过；反算组合数量核对一致。
月度模板 12 列，与字典逐列核对一致，无数据记录。

正常情况、错误 Python 系列、32 位、未使用虚拟环境、缺包、版本不匹配、
不完整依赖声明、重复声明、空依赖文件和原生导入进程崩溃均已检查。
不在虚拟环境执行时实际返回非零退出码；不能把已有全局依赖当项目环境。

最初安装的 NumPy 原生库有一个文件长度及摘要与安装记录不符，导入崩溃。
已从重新取得的同版本 wheel 重装修复，再核对三项核心库全部原生文件摘要
通过；numpy/pandas/matplotlib 分别核对 20/44/8 个原生文件。
检查脚本使用子进程导入，原生库崩溃时也能报告失败。

## 本工作区实际运行命令

从工作区根目录调用项目解释器：

```bash
.venv/bin/python scripts/check_env.py --output reports/environment_P01.json
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pip check
```

在你们共享仓库里首次安装的完整步骤见 README；Windows/macOS 命令已准备，
**本次没有在 Windows/macOS 实际运行**。本次也没有运行行情下载和回测。

## 输出与后续

应看到环境 JSON 的 PASS、测试 OK 和无依赖冲突。
requirements、脚本、文档和检查证据可纳入仓库；.venv 和市场原始数据不入 Git。
先由 A 导入同一共享仓库的 chore/bootstrap 分支，B 按 P02 复现并阅读契约。
公共接口经确认并合并后进入 P03，小样本试取、审计股本/市值口径及实际覆盖。

没有真实行情、市值、上市日期、历史 ST、退市或交易日历，不能交付正式
真实面板。历史市值口径未决定，不允许拿当前市值/股本补历史。
本阶段没有金融实证结果。
