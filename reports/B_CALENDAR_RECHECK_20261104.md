# B 日历内容复核与接续交接（2026-11-04）

本机按A现有命令重取新浪日历，快照W2-20261104T082435Z-development_calendar，8797日，1990-12-19至2026-12-31。
原字节SHA256：172f3b5360876bb7cf1ce714da28124390690d25b002814c2c43fc971c434e2d。
仅CRLF转LF后SHA256：1d5ff82a6718fc4e19b95c98456813043b30aeaa1b452d591376b1d427c2b60d，与A旧快照摘要完全一致。原文件保留，未覆盖为旧快照。

对允许收益月2018—2024的面板，独立日历核对85个信号/退出月末对，零差异。此独立是相对面板而言，仍使用同一新浪源，不声称第二数据源核验。没有计算2025表现。

补齐main中的日历核验代码、测试和日历摘要后，本机103项测试通过。此前101项缺两项日历测试；首次补齐时缺摘要文件导致1错，补齐后已通过。日志reports/local/B_nov4_calendar_tests.txt。

环境：requirements-data.txt已安装；py-mini-racer与mini-racer共用模块产生DLL冲突，按原锁定版无依赖强制重装py-mini-racer==0.6.0后日历取数成功。共享依赖文件未修改，安装顺序冲突仍需后续干净环境处理，不把pip安装成功等同于全部接口兼容。

运行：
```powershell
.\.venv\Scripts\python.exe scripts/fetch_period_batch.py --batch development_calendar
.\.venv\Scripts\python.exe scripts/verify_trade_calendar.py --summary reports/W2-20261104T082435Z-development_calendar/batch_summary.json --month 2018-04
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

日历文件原字节自校验通过；2018-04月末2018-04-27。与A旧摘要的一致性指仅统一换行后的内容，非原字节相等。明细reports/local/B_calendar_recheck.json。

请A接续：评审本日历结论，并把协作板中的日历本机复核更新为内容核验通过。原始价格快照复核未完成；请提供允许在双方电脑间分发的原始批次交付办法（不进Git），或精确重建清单及字段级比较口径，优先动量前置和桥接、四笔缺价所在年份。须保留日期、参数、复权口径、原文件校验值，不只给最终收益。若许可不允许分发，提供可重建定位即可。不要把新浪无行情直接当成已由停牌公告证实。

本次不改估值和停牌规则、不缩短窗口、不解封2025、不扩样。业务验收仍false；价格快照与公司行动历史语义尚未由B独立重核。A exposed记录保留。
