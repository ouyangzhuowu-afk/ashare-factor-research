# P05 运行与复现

从共享仓库或解压后项目根目录运行；首次导入先读仓库现有规则。
项目统一 64 位 Python 3.12.x。完整交付包附带真实快照，Git 源码不含行情。

## 附带快照的离线重放

Windows PowerShell：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-data.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/check_env.py --output reports/local/environment.json
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/build_panel.py --snapshot P05-20261010T015927Z-59788f32
```

macOS/Linux：

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-data.txt
.venv/bin/python -m pip check
.venv/bin/python scripts/check_env.py --output reports/local/environment.json
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/build_panel.py --snapshot P05-20261010T015927Z-59788f32
```

本次只实际验证 Linux。第一次安装依赖需网络，面板重放本身不访问行情网络。
成功看到环境 PASS、22 tests OK、rows=40、unknown=40、formal_research_ready=false。

输出在 data/processed/P05-20261010T015927Z-59788f32：monthly_panel.csv（十二列）、
panel_evidence.csv（逐行证据）、calendar.csv（80 日）。同快照重放字节相同；
摘要不符或已有输出被修改时退出 2，不能静默覆盖。

## 仅有源码时重新下载

完成环境安装后运行：

```bash
.venv/bin/python scripts/collect_panel_data.py --timeout 20
```

Windows 将解释器替换为 `.\.venv\Scripts\python.exe`。新快照编号出现在最后
输出与 reports 目录中，再把新编号传给 `scripts/build_panel.py --snapshot`。
不能用新数据覆盖旧编号。下载有请求/审计失败时返回 1，仍保留所有实际返回。
本次 25 请求、24 项字段通过，沪市终止表公司标识不唯一而审计失败。

独立日历缺失时不生成面板；缺股票行情时保留对应月份的 false 不可用记录。
缺月不跨月填充，价格陈旧为 false；上市年龄按六个自然月，不用 180 天。
确定排除原因优先 false，同时保留未知原因；其他缺证据状态保持 unknown。

截点来自新浪独立日历，并与交易所 2017/2018 休市公告逐日核对固定窗口。
股本已是股，不再乘 10000；原价×同日历史流动股本为 float 市值，复权价
不用来估值。当前上市/终止表不能证明历史 ST、完整历史退市状态或股票池。

本面板用于字段、口径、时点和异常流程检查。B 只能使用 eligible=true，
本次每月该数量为零，不能开展正式五组收益实验，也不能手改 unknown 放行。
股本事件和复权公司行动仍需独立核验。下一段见 PROGRESS.md。
