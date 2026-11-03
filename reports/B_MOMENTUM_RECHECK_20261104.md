# B 动量前置补数复核（2026-11-04）

核对输入：main `477f7234540ed8b0cec341af69f812c67f8f0611`。Python 3.12.13。

- 对照本机补数前面板：恰好59行发生变化，且仅momentum_120_20与score_notes各59格；其他列不变。
- 全套101项测试通过，日志reports/local/B_nov4_tests.txt。
- evaluate_factor_panel.py及audit_week2_b.py均实跑成功，336行月度诊断、8组允许时期/因子独立核算通过。
- 开发期动量仍blocked，第一处错误为2018-04持仓next_close_adjusted缺失；动量阻断月份从9降至4。其余三因子仍各4个。
- 与补数前本机摘要对比，validation及stability两个完整子对象均相等，未据表现修改因子选择。
- 面板sha256：5f5ba94aa6021e65031c0c75c34e701eab67c9171936ca29658f53595475cb8a。

复跑（项目根目录）：
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/evaluate_factor_panel.py
.\.venv\Scripts\python.exe scripts/audit_week2_b.py
```

详细诊断reports/local/week2_B_audit/，共享本次摘要B_MOMENTUM_RECHECK_20261104.json。旧B_WEEK2_ACCEPTANCE记录的是补数前快照，不覆盖历史证据。

限制：这是计算复核，不是原始日线独立重下载；本机没有A原始快照，无法独立重证复权桥接与历史数据源。独立日历仍待本机原文件/重建核验。缺价规则、120日窗口不变，未填零、删股或拼接开发期净值。2025与扩样闸门保持关闭，A已接触2025表现的记录不变；第二周业务验收未通过。请A评审本复核记录。
