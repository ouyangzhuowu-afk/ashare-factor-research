# B 第一周离线教学运行说明

## 当前状态与范围

已合并共同约定PR #2。开发依据为A的PR #3源代码快照，尚未合并A的数据PR，不代表A的原始数据已经在B电脑复现。B本次没有下载行情，没有进入正式因子研究、成本或统计阶段。

本地Git原先没有任何提交、没有远端地址；通过已授权的GitHub连接按固定提交恢复源文件，保留了本地原有Word和说明。当前分支为codex/week1-demo-backtest。文件快照不是完整Git历史，GitHub上的PR和commit才是远端进度依据。

## 环境与运行

统一使用64位Python 3.12，在项目根目录执行。Windows：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/check_env.py --output reports/local/environment_B.json
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/demo.py
```

macOS/Linux将解释器命令替换为python3.12和.venv/bin/python。测试使用标准库unittest，不需pytest或行情依赖。生成模拟fixture的命令是python scripts/make_demo_fixture.py，默认运行demo不重写输入。

## 应看到的结果

默认输出在reports/local/demo/，该目录已被A的.gitignore忽略：

- holdings.csv：30条持仓，3个信号月，每月10只；包含排序方向、权重、研究区间、单股收益和加权贡献。
- group_returns.csv：15条组收益，3期乘5组。
- nav.csv：20条净值，4个时点乘5组，包含初始1。
- coverage.csv：每个信号月的true/false/unknown数量。
- nav.png：标题标明模拟数据，Q1最小市值、Q5最大市值。
- summary.json：模拟标识、研究模式、输入校验值、环境和最终净值。

Q1期末1.157625，Q2为1.061208，Q3为1，Q4为0.970299，Q5为0.941192。浮点尾差用1e-10级别容差核对，不作字符串相等比较。

## 手算与必须理解的内容

2017-12的Q1持有SIM000001与SIM000002，各权重0.5，两只调整价格均从100到105。因此组合收益0.5×5%＋0.5×5%=5%，净值1×1.05=1.05；连续三期1.05的三次方为1.157625。

额外测试把两只下月价格改为110和96，组收益应为0.5×10%＋0.5×(−4%)=3%。这证明代码按持仓权重计算，不只是复制预设5%。另外修改一只股票当月市值，分组必须随当月变化。

教学夹具故意保持排序稳定，模拟市值与模拟价格是独立输入，不宣称来自真实股本或公司行动。最终月份仅作退出标签；退出时eligible变为unknown也不能删除此前已经选入的持仓。

## 限制与交接

入口仅接受模拟标识，真实P05的unknown面板不得放行。此版本没有执行、现金、手续费、停牌估值或退市回收模型，研究entry_date/exit_date不是成交日期。因子全并列只证明分组确定性，不证明存在有效信号。

数据契约差异与待A确认事项见B_WEEK1_PROTOCOL_REVIEW.md；环境、测试与运行证据见reports/B_WEEK1_DELIVERY.md。请A运行并审阅，不仅检查图表外观。
