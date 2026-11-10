# B 第四周新环境复现记录（2026-11-10）

固定源码为 main `e7d6e9fca77f509e84f689b7a80f9ed578c012f1`。从 GitHub 按该提交提取复现所需的 74 个文件到单独目录，逐文件计算 Git blob 哈希并与提交树比对，74/74 相符。目录无 `data/raw`，新建 Windows Python 3.12.13 venv，仅安装该提交的 `requirements.txt`。环境检查显示 14 个版本全部匹配。此处验证的是固定提交的文件子集，完整克隆可由持仓库权限的复核者按同一提交重现。

在源码目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/check_env.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/evaluate_factor_panel.py
.\.venv\Scripts\python.exe scripts/report_research_sensitivity.py
.\.venv\Scripts\python.exe scripts/demo_delayed_execution.py
```

| 核对项 | 实际结果 |
| --- | --- |
| 测试 | 103 项通过 |
| 已提交面板的研究版 | 840 行进入允许区间。开发期四因子 blocked，验证及稳定期各四因子完成。共享摘要仅 Windows 路径分隔符不同 |
| 逐季描述统计 | 8 组输出，JSON 与仓库摘要逐项一致 |
| 延迟执行演示 | 单边 0/10/30 bp 末净值分别 0.99、0.9870349430788994、0.981134363609073，模拟期末估值 |
| 日期保护 | 摘要 `final_test_performance_computed=false` |

研究面板 SHA256 为 `5f5ba94aa6021e65031c0c75c34e701eab67c9171936ca29658f53595475cb8a`。本机证据在 `reports/local/B_week4_e7d6e9f/`，含对象清单和测试日志。此运行覆盖仓库面板到评价和描述统计的链路。原始行情取数和全链路面板重建是独立验收项。

继续以人名、股数和日期检索 000333 限售明细，找到的可核资料仍是已审计的验资与年报。两笔登记日期和李飞德的逐笔原因仍待原始登记明细。已复现的范围可进入报告编写，真实执行与正式推断仍受协作板所列证据及样本门槛约束。
