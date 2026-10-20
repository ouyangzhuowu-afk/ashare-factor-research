# B 第一周交付与验证记录

日期：2026-10-20。状态：本机实现与运行验证通过，待A交叉运行评审。真实数据审计的原始证据独立复现尚未完成。

## 基础与环境

- 共同约定PR #2已由A于2026-10-19合并到main，commit为c78ef5d09534a4341a043b1e1745cfb3d7539e1a；本次核验后未重复合并。
- 集成依据是待合并A PR #3提交0229b42d80f52cdc299aa37f917a6e2ffddb795f。未擅自合并或批准A的PR #3/#4。
- Windows 11，64位Python 3.12.13，项目独立.venv；全部requirements.txt版本匹配。A报告Python 3.12.14，补丁号不同已记录，主次版本与依赖相同。
- pip check实际输出No broken requirements found；check_env实际status=PASS。完整主机路径保留在本地reports/local/environment_B.json，不在共享记录重复。
- 依赖安装曾遇网络失败，随后使用官方PyPI安装成功；未修改锁定版本、全局Python或A的依赖文件。

## 实际验证

从根目录运行 .venv/Scripts/python.exe -m unittest discover -s tests -v：37项OK，包含A的22项及新增B的15项。A测试均为代码与合成输入验证，不等于重新下载了真实数据。

B覆盖已知答案、初始净值、权重和、乱序稳定、并列代码排序、不能整除的组大小、少于5只、未知/false不放行、全局及单股缺月、日历缺月、重复主键、价格及市值的空/零/负/无穷、陈旧退出价、退出资格变化不删持仓、未来价格不改此前分组、当月市值变化、异质单股收益加权、真实标识/混口径/混快照/布尔状态拒绝。

实际运行scripts/demo.py成功，输出30条持仓、15条组收益、20条含初始值的净值，三个信号月均10只明确true。

| 组别 | 每期组收益 | 三期末净值 |
| --- | --- | --- |
| Q1 最小市值 | 5% | 1.157625 |
| Q2 | 2% | 1.061208 |
| Q3 | 0% | 1 |
| Q4 | −1% | 0.970299 |
| Q5 最大市值 | −2% | 0.941192 |

图表已经目视检查，标题含模拟数据，横轴为四个实际夹具日期，初始净值为1，Q1/Q5方向明确。全部数值为人为构造的模拟结果，不代表市场表现。

## 文件与运行

- 核心：src/ashare_size/backtest/demo.py。
- 入口：scripts/demo.py；模拟夹具生成器scripts/make_demo_fixture.py。
- 输入：tests/fixtures/demo_monthly.csv、demo_calendar.csv。
- 检查：tests/test_demo_backtest.py。
- 说明：docs/B_WEEK1_RUNBOOK.md与B_WEEK1_PROTOCOL_REVIEW.md。
- 默认本地输出：reports/local/demo/，被.gitignore忽略；共享验证摘要在reports/B_WEEK1/。

## 尚待完成

A运行并评审B的持仓、收益和净值；A/B共同处理协议目标、时间划分、分组标签与日期字段差异；获取允许使用的真实快照后独立核验原始证据。正式研究和执行/成本引擎未开始。A的12列交接保留，公共规则未被B单方面改写。
