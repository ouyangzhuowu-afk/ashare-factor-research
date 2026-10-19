# P03 运行与复现

从共享仓库根目录执行。首次导入前须与仓库已有说明及 AGENTS.md 对齐。
Python 为项目已约定的 64 位 3.12.x；不激活环境也能直接运行。

Windows PowerShell：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-data.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/pilot_data.py --timeout 20
```

macOS/Linux：

```bash
.venv/bin/python -m pip install -r requirements-data.txt
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/pilot_data.py --timeout 20
```

本次实际 Linux 请求使用 `--timeout 15`。范围与名单在脚本中预先固定；每次
运行产生新快照，原始返回不会覆盖上一批。命令打印逐项状态并写 reports。
含失败的试取返回退出码 1，这不表示没有取得其他成功返回。

生成文件：

- data/raw/<快照编号>：AKShare DataFrame 原样返回列的 CSV，不入 Git。
- reports/<快照编号>/request_plan.json：预选请求与来源文档。
- reports/<快照编号>/requests.jsonl：逐项状态、字段、范围、SHA256 与失败。
- reports/<快照编号>/summary.json：请求汇总与尚未通过的门槛。
- reports/<快照编号>/pair_audit.json：同日配对、股本、跨来源单位和反算核对。
- 本次另附 field_coverage.csv，便于浏览实际字段和失败情况。

不重新联网，仅重放已取得快照的配对审计：

```bash
.venv/bin/python scripts/pilot_data.py --audit-only P03-20261009T165851Z-e94b7403
```

Windows 将开头解释器改为 `.\.venv\Scripts\python.exe`。
此命令要求本地保留对应 data/raw 文件；源码仓库不上传原始市场数据，单纯
克隆仓库没有原始快照时必须先执行试取。原始摘要不符会报错，不能静默复用。

本次三只新浪原价与后复权各有 80 个共同日期；但上市日期、历史 ST、退市
覆盖和交易日历缺失，所以 formal_panel_ready 始终是 false。
不能把试取成功自动升级成月度 eligible=true。
