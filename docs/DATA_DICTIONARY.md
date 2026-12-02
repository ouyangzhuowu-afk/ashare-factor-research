# 数据字典：月度研究输入 v1

负责人 A；交接对象 B。起步以手册 P01 的字段为准，后续增加字段先共同确认。
CSV 使用 UTF-8、逗号分隔、小数点为点；数字不带千位逗号和单位后缀。
当前只有表头模板，没有真实记录。

## 月度面板

主键是 `stock_id + signal_month`。同一正式输入文件只能有一种市值口径和
一个数据快照；不同快照存不同文件，不能靠 snapshot_id 放宽主键。

| 字段 | 类型/单位 | 含义与约束 |
| --- | --- | --- |
| `stock_id` | 字符串 | 沪深真实股票使用六位原代码，如 `000001`；保留前导零。交易所映射单独保存，不凭数字类型推断。模拟代码必须与真实股票区分。 |
| `signal_month` | `YYYY-MM` 字符串 | 形成排序的自然月，不是收益所属月份。 |
| `asof_date` | `YYYY-MM-DD` | 经交易日历核验的该月市场最后交易日，信号在该日收盘后形成。尚未取得日历，不能用周一至周五自动替代。 |
| `price_date` | `YYYY-MM-DD` 或空 | 当月实际使用的原价与调整价的共同价格日期；不得晚于 asof_date。早于截点则是陈旧价；两种价未能在同日匹配不能硬拼。 |
| `close_raw` | 数值，元/股 | 不复权收盘价。正常价格必须为有限正数，用于构造市值。 |
| `close_adjusted` | 数值，调整价格尺度 | 经审计、同股票同快照统一方法的调整收盘价。用于研究收益；不能乘股本算市值。调整方法记录在快照说明中。 |
| `market_cap` | 数值，元 | 同日不复权价格 × 对应口径历史股本；或经过核验的历史市值。不可用当前值回填，必须为有限正数才能排序。 |
| `cap_type` | `total` / `float` / `unknown` | 分别是总市值、流通市值、尚不确定；unknown 不可进入正式排序。不把 outstanding_share 自动解释为总股本。 |
| `eligible` | CSV 字符串 `true` / `false` / `unknown` | true=已通过全部约定筛选；false=有确定的排除原因；unknown=证据不足，不能默认合格。B 仅使用明确 true 的记录排序。 |
| `exclusion_reason` | 字符串，可为空 | true 时为空；false/unknown 时明确原因，多原因用分号连接，如 `st_status_unknown;listing_date_unknown`。 |
| `source` | 非空字符串 | 来源与接口，例如 `AKShare:<接口名>`；多来源在快照文件中逐字段映射。模拟数据固定为 `SIMULATED`。 |
| `snapshot_id` | 非空字符串 | 对应不可变的数据批次；快照说明保存获取时间、接口版本、请求参数、原始文件校验值、缺口与调整方法。模拟以 `SIM-` 开头。 |

数值缺失留空，不用零、当前市值或向后填充代替。不把字符串 `"false"`
直接转成 Python bool（非空字符串会变成 True）。读取时把代码、月份、
eligible、source、snapshot_id 显式设为字符串；状态只对字面量 true 判合格。

历史 ST 未知或上市日期未知，没有其他确定排除证据时，eligible=unknown。
若已有确定的排除证据，eligible=false，但仍保留全部未知原因。
未来收益缺失不反过来改写当月 eligible；持仓收益缺失交 B 按规则处理。

## 日线规范

日线主键 `stock_id + date`；字段至少保留 stock_id、date、close_raw、
close_adjusted、volume_shares、amount_cny、source、snapshot_id。
date 用实际交易日期；成交量统一为股，成交额统一为元。原接口的手、股、
万元等转换须经过 P03 实际审计，不能所有来源套一个换算系数。
原始字段在 data/raw 保留；标准化表不覆盖原始文件。
后续交易版所需开盘价、停牌、涨跌停状态待独立核验。

## 配套证据表（在 P03/P05 实现）

| 表 | 必须保存的证据 |
| --- | --- |
| 股票基础表 | 股票代码、交易所、板块、上市日期、退市日期、来源与覆盖状态 |
| 历史股本表 | 股票、日期、股本（股）、口径、实际生效日期和可得时点 |
| 历史状态表 | ST/风险警示与交易状态、生效区间、证据来源；未知明确标记 |
| 市场交易日历 | 真实交易日期、来源和快照；不用股票最后有行情日代替市场截点 |
| 快照说明 | 来源、参数、版本、下载时间、校验值、复权方法、失败和缺口 |

P05 已产生十股四个月流程面板、panel_evidence.csv 和独立 calendar.csv，快照为
P05-20261010T015927Z-59788f32。十只上市日期已从交易所当前基础表取得；
仅使用历史上市事件日期，当前简称与当前股本均不进入历史信号。
该快照当时没有 ST/退市查找表，40 行都是 unknown，文件保持原样。

2026-10-23 的重放在 `reports/P06-sample-panel/`：构建器读简称链和历史池，
十股四个截点全部写成 eligible=true。范围是这十只预选股票，不是全市场。

panel_evidence.csv 逐行保留上市日期/来源、满六个自然月判断、历史 ST/退市
覆盖状态、实际股本日期/股数和价格陈旧标记。原价、复权价与股本必须同日；
不跨月填充价格、复权价或股本。缺月、缺价、陈旧或股本不一致明确 false，
其他证据不足保持 unknown；两种情况都保留全部未知原因。
source 中 listing:unknown 表示未取得对应上市证据，不能读成请求成功。
`status_lookup` 仅当 coverage=covered 时去掉 historical_st_unknown；
st_status 不是 normal 时记 eligible=false。简称链出现 ST 标记但没有生效日期时
仍是 unknown。`delist_lookup` 仅当 coverage=covered 且 active 时去掉退市未知；
active 为 false 时记 delisted_at_cutoff。两个查找表都未提供时保持 unknown。
eligible=true 只在确定排除和未知原因都为空时由构建器写出。不能手改 CSV。

## 第二周因子面板（`reports/W2-factor-panel/factor_panel.csv`，23 列）

由 `scripts/build_factor_panel.py`（配合 `scripts/apply_momentum_prehistory.py` 补齐 2017 年动量前置）生成，面向十股样本 2017-12 至 2025-12 信号月（970 行），与 `src/ashare_size/backtest/period_reader.py` 适配对接。

| 字段组 | 字段名 | 含义与约束 |
| --- | --- | --- |
| 主键与截点 | `stock_id`, `signal_month`, `asof_date` | 六位字符串代码、`YYYY-MM` 信号月、市场月末交易日；`stock_id + signal_month` 唯一 |
| 价格与市值 | `close_raw`, `close_adjusted`, `outstanding_share`, `float_market_cap_yuan`, `cap_type`, `total_mv_yi`, `total_mv_date` | 当日原价（元）、后复权价、历史流通股本（股）、流通市值（元，`cap_type=float`）；`total_mv_yi`/`total_mv_date` 仅为百度月频总市值对照列（亿元），不进入 `size_score_float` |
| 四个正式 score | `reversal_20`, `momentum_120_20`, `low_vol_20`, `size_score_float`, `score_notes` | 按市场交易日历滞后计算；缺价或窗口不足留空并在 `score_notes` 注明原因，不填 0、不向前/向后填充 |
| 资格筛选 | `eligible`, `exclusion_reason` | 字符串 `true` / `false` / `unknown`；非正价格、缺价、股本不一致或状态未覆盖均不得标为 `true` |
| 研究版标签（仅供 B 评价） | `research_return_month`, `research_return_phase`, `next_asof_date`, `next_close_adjusted`, `next_label_status`, `price_convention` | 按被预测收益月份归属阶段（`development`/`validation`/`stability`/`final_test`/`exit_buffer`）；缺下月末价留空并标 `missing`，不得静默删股或填 0 |

与 v1 12 列月度表（`docs/monthly_panel_header.csv`）的差异说明：
- v1 表用于 P05/P06 流程与教学示范；W2 因子面板在此基础上展开了四个正式因子 score、总市值对照列与研究版次月退出标签，并由 `period_reader` 负责阶段隔离读取。
- W2 因子面板当前不含逐行 `source` / `snapshot_id` 列，对应来源、口径确认与快照说明记录在同目录 `reports/W2-factor-panel/summary.json` 中；未来若扩全市场再升级为单表完整溯源版本并同步本字典。

