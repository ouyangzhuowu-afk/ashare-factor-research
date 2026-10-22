# P06 交付说明：历史状态与公司行动审计

负责人：A。日期：2026-10-19 UTC。
状态快照：`P06-20261019T061500Z-status`。价格快照仍为
`P05-20261010T015927Z-59788f32`（未改写已冻结 P05 输出）。

## 做了什么

1. 采集深交所简称变更全表、十股分红、十股巨潮股本变动、新浪曾用名。
2. 实现 `status_events` / `corp_actions` 与离线审计脚本；面板可选用带覆盖的
   ST 状态，但**不会**因部分 ST 核验通过就放行正式研究。
3. 对沪市终止表重复代码与“暂停上市日期”语义再次记录为硬缺口。
4. 新增 8 项单元测试；全库 30 项测试通过。

## 关键数字

- ST 覆盖：40 个股票×截点中 **12 covered / 28 uncovered**。
- covered 股票：000001、000002、000063（截点简称均为 normal）。
- 日线股本跳变未全部匹配：000002（数值对不上巨潮已流通）、000333（2018-03-30）。
- 窗口内分红除权：0。
- overlay 面板：eligible 仍全部为 unknown（退市历史覆盖仍 unknown；多数 ST 仍 unknown）。

## 明确不做/不能声称

- 不用当前 ST/`stock_zh_a_st_em` 回填 2017–2018。
- 不把“未出现在当前终止表”写成当时未退市。
- 不把巨潮万股对齐或适配器内部一致性写成公司行动已独立验证。
- 不开展真实五组收益研究；`formal_research_ready=false`。

## 第二周首段（2026-10-20，同 PR）

1. 覆盖审计计划：`docs/WEEK2_COVERAGE_PLAN.md`。
2. 沪市/巨潮源探查证据：`reports/P06-source-survey/`（无带日期沪市更名；空关键词≠非 ST）。
3. 离线覆盖矩阵生成器与种子矩阵：`reports/WEEK2-coverage-matrix/coverage_matrix.json`。
4. 原因码写入 `status_events.COVERAGE_REASON_CODES`；仍不放行正式研究。

## 2026-10-21 增量

- G4 跳变差异：`reports/P06-share-jump-diffs/`（近邻解释，非验证）。
- G1 公告标题扫描：`reports/P06-source-survey/sh_notice_st_title_probe.json`（无生效区间）。
- G5 取数计划：`period_fetch_plan.json`（8 批未执行）。

## 下一步（仍属 A）

1. 另寻带生效起止的沪市 ST 区间源（公告标题仅线索）。
2. 000333 等无更名记录保持 unknown。
3. 书面确认股本字段语义/日期窗后，再讨论匹配规则；补分红核验样本。
4. 按 `period_fetch_plan.json` 分段小批取数并回填矩阵；不因扩期放宽门槛。
