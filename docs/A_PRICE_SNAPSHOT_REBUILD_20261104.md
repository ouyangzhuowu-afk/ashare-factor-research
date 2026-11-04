# A 交给 B 的价格原始快照重建清单（2026-11-04）

日期：2026-11-04（Asia/Shanghai）。这是可直接转发的交接。
A 接受了 B 的日历内容核验（PR #18，main `ef89cf5ba4c23483ee4152548971f8f02bae704e`）。
价格原始快照仍要 B 在本机独立重核。这不是第二周业务验收。
GATE-2025 与 GATE-UNIVERSE 仍关闭。开发期动量仍因 2018-04 缺价整段停止。

A 本次不另下数据，不把原始行情提交进 Git，不填停牌价，不缩短 120 日窗口。

## 要做什么

原始 CSV 不进 Git。优先在 B 本机重建，不分发原文件。

来源一律是新浪 AKShare `stock_zh_a_daily`：未复权 `adjust=""`，后复权 `adjust="hfq"`。
股票就是 `P05_TEN_STOCKS` 那十只，顺序与已提交摘要一致：000001、000002、000063、000333、600000、600030、600036、600519、601318、603777。
不拼东财。

新快照会带新的时间戳，不会改写已提交摘要里的 sha256。
新文件写到新的 `data/raw/W2-<新时间戳>-<batch>/`。不要覆盖 `data/raw/<旧 snapshot_id>/`，也不要改已提交的 `batch_summary.json`。
新摘要放到 `reports/local/`（该目录不进 Git）。对账结论写回协作板或一份短证据文档。

同一字节指新文件的 `raw_sha256` 与已提交摘要里对应文件的 `raw_sha256` 相同。
只有换行不同时，照日历那次的写法单独记录：原字节 hash，以及仅 CRLF→LF 之后的 hash。
换行对齐之后仍不同，再做字段比较，并把差异逐条写明。禁止默默用新文件替换旧快照。

## 优先批次

先做这四批。已选股票缺下月末价的四笔，落在 2018 与 2021 两批里。
缺口清单里还有 2019 与 2022 的块，这次先不扩到那两年。

| 用途 | 怎么取 | 日期窗 | 已提交 snapshot_id | 已提交摘要 | 期望 |
| --- | --- | --- | --- | --- | --- |
| 动量前置 | CLI：`development_ten_stock_daily_2017_prehistory` | 20170101–20171130 | `W2-20261103T111534Z-development_ten_stock_daily_2017_prehistory` | `reports/W2-20261103T111534Z-development_ten_stock_daily_2017_prehistory/batch_summary.json` | 20/20。逐文件对照摘要里的 `rows` 与 `raw_sha256`。摘要里 000002 已是 218 行，000063 已是 214 行，其余多为 223 行。短的不要补齐 |
| t−20 桥接 | CLI 没有这个 choice。按下方同参数自取 | 20171201–20180531 | `W2-20261103T111807Z-momentum_lag20_bridge_201712_201805` | `reports/W2-20261103T111807Z-momentum_lag20_bridge_201712_201805/batch_summary.json` | 20/20。000063 原价与后复权都是 89 行，这是停牌缺口，不要填。其余已提交记录是 120 行。成功那次的摘要注明超时重试为 180 秒。这批不替换已审计的 2018 全年批次 |
| 缺价重点年 2018 | CLI：`development_ten_stock_daily_2018` | 20180101–20181231 | `W2-20261022T034753Z-development_ten_stock_daily_2018` | `reports/W2-20261022T034753Z-development_ten_stock_daily_2018/batch_summary.json` | 20/20。对照 `reports/WEEK2-coverage-audit/price_calendar_gaps.json` 三块，见下方 |
| 缺价重点年 2021 | CLI：`development_ten_stock_daily_2021` | 20210101–20211231 | `W2-20261022T150652Z-development_ten_stock_daily_2021` | `reports/W2-20261022T150652Z-development_ten_stock_daily_2021/batch_summary.json` | 20/20。000063 的 2021-03-31 单日缺失必须还在。已提交摘要里 000063 是 242 行，其余多为 243 行 |

三批有 CLI 的，在仓库根目录：

```bash
python scripts/fetch_period_batch.py --batch development_ten_stock_daily_2017_prehistory
python scripts/fetch_period_batch.py --batch development_ten_stock_daily_2018
python scripts/fetch_period_batch.py --batch development_ten_stock_daily_2021
```

脚本默认单次请求超时 45 秒。某只超时就记下来，用 `--timeout 180` 重取该批的新快照，并在证据里写实际超时。
超时或失败的半截文件不要拿去对旧 sha256，也不要覆盖旧目录。整批 20 条都是 `passed_checks` 之后再比。

## 桥接：CLI 没有该 choice，按同参数自取

`scripts/fetch_period_batch.py` 的 `--batch` 只有 `development_calendar` 和 `YEAR_BATCHES`。
没有 `momentum_lag20_bridge_201712_201805`。这次不要改共享脚本，也不要为了能跑通去加 choice。

与已提交摘要相同的请求参数：

| 项 | 值 |
| --- | --- |
| endpoint | `stock_zh_a_daily` |
| symbol | 交易所前缀 + 代码，例如 `sz000063`、`sh600030`。前缀来自 `P05_TEN_STOCKS` |
| start_date / end_date | `20171201` / `20180531` |
| adjust | 每只两次：`""`（未复权，文件名用 `raw`）和 `"hfq"`（后复权） |
| 写文件 | `DataFrame.to_csv(path, index=False, encoding="utf-8")`，与 `fetch_daily` 相同 |
| 校验 | 文件原始字节的 sha256，字段名仍叫 `raw_sha256` |
| 必有列 | `date`、`close`、`outstanding_share`。缺列在脚本里是 `schema_mismatch`，不能当成通过 |
| 超时 | 180 秒，对应摘要注记 `retried_timeouts_at_180s` |

下面这段只在本机跑。它调用现有的 `fetch_daily`，原始 CSV 进 `data/raw/`，摘要进 `reports/local/`，都不提交。

```bash
python - <<'PY'
import importlib.util
import json
from datetime import datetime, timezone

spec = importlib.util.spec_from_file_location(
    "fetch_period_batch", "scripts/fetch_period_batch.py"
)
fb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fb)

start, end = "20171201", "20180531"
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
snapshot = f"W2-{stamp}-momentum_lag20_bridge_201712_201805"
raw_dir = fb.ROOT / "data" / "raw" / snapshot
raw_dir.mkdir(parents=True)
records = []
index = 0
for stock_id, exchange in fb.P05_TEN_STOCKS:
    for adjust in ("", "hfq"):
        rec = fb.fetch_daily(stock_id, exchange, start, end, adjust, raw_dir, index, 180)
        records.append(rec)
        index += 1
        print(f"{index}/20 {stock_id} adjust={adjust!r}: {rec.get('status')} rows={rec.get('rows')}")

out = fb.ROOT / "reports" / "local" / f"{snapshot}_batch_summary.json"
out.parent.mkdir(parents=True, exist_ok=True)
payload = {
    "snapshot_id": snapshot,
    "batch_id": "momentum_lag20_bridge_201712_201805",
    "compared_to": "reports/W2-20261103T111807Z-momentum_lag20_bridge_201712_201805/batch_summary.json",
    "start_date": start,
    "end_date": end,
    "timeout_seconds": 180,
    "records": records,
}
out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(out)
PY
```

## 怎么比

用 `stock_id` + `adjust` 对齐。新路径里的时间戳不同，不要求路径字符串相同。
每条都要留下：请求参数（endpoint、symbol 或 stock_id/exchange、start、end、adjust）、行数、原文件 `raw_sha256`。
不只报最终收益。这次对账不要跑评价，也不要改面板。

1. `rows` 与 `raw_sha256` 都相同：记为同一字节。
2. hash 不同：写下两边的完整 hash。再计算把 CRLF 换成 LF 之后的 hash。只有换行不同，就照 `reports/B_CALENDAR_RECHECK_20261104.md` 那样写明，不能写成原字节相等。
3. 换行对齐后仍不同：按 `date` 对齐，比较 `close` 和 `outstanding_share`。`adjust="hfq"` 的文件里，`close` 是后复权收盘价；`adjust=""` 的文件里，`close` 是未复权收盘价。列出只在一侧出现的日期。
4. 整批结论写回协作板或短证据文档。差异单独成段。不要默默覆盖旧快照。

20 条的完整 hash 以各批已提交的 `batch_summary.json` 为准。下面只摘缺口相关文件，方便先看短文件有没有被填长。摘录不能代替 20 条全对。

| 文件 | rows | raw_sha256 |
| --- | --- | --- |
| 桥接 000063 未复权 | 89 | `f4410c98df4c3c9941b0c5fc95ef80b0013425d10926d19b2e72cfd9a5fd7ba3` |
| 桥接 000063 后复权 | 89 | `4e548b3d05f6f4977582f3d98fcf6a752588462eb97a6a711954b3cf1453b207` |
| 2018 000063 未复权 | 204 | `1a78368ff160c2917085204d2ddd906c7ae551308aea047a08418a721f6e4659` |
| 2018 000063 后复权 | 204 | `74f2cfd7809258a16c945d5b7bc167c73a6e84718dffe57c01aaf530457a0d78` |
| 2018 000333 未复权 | 214 | `4a27850925fd8e4b31d0a6e4c4068414e291899036e2d37eda2c3d1d2d2f7045` |
| 2018 000333 后复权 | 214 | `e38c19bf78273c5732d85a3dad67dd001253dc23d50b607f9bf096b90c8a545d` |
| 2018 600030 未复权 | 239 | `1044ec84742d248ad73a4e8b055bd37bff1a11cdd3c92c5e809ec6ca1185c2bb` |
| 2018 600030 后复权 | 239 | `526fd069c58444d9a2791680a40d1afada15c85461a51ab062f9ad6c2fdb27f7` |
| 2021 000063 未复权 | 242 | `1537d1707a8ba3bd517efc125987284e64b4cd7b5f14690d820016bf36059fdd` |
| 2021 000063 后复权 | 242 | `f6a562400ec198a7b526f8d2fa916cf2be06caa141181684e9396dbdbfd1f820` |

## 缺口必须还在

规则见 `reports/WEEK2-coverage-audit/price_calendar_gaps.json` 与 `docs/A_CALENDAR_AND_GAPS_20261103.md`。
缺口指新浪交易日在这只股票的文件里没有该行。没有行情，不等于已经由停牌公告证实。仓库里没有另附交易所停牌公告。

协议下不能填停牌或缺价，不能用相邻有价日代替月末。

这次重核要确认下面这些日期在对应个股文件里仍然没有行：

| stock_id | 区间 | 缺失交易日 | 落在哪批 |
| --- | --- | --- | --- |
| 000063 | 2018-04-17 至 2018-06-12 | 39 | 2018 全年；其中到 2018-05-31 的部分也在桥接文件里，所以桥接是 89 行而不是 120 行 |
| 000333 | 2018-09-10 至 2018-10-26 | 29 | 2018 全年 |
| 600030 | 2018-12-25 至 2018-12-28 | 4 | 2018 全年 |
| 000063 | 2021-03-31 | 1 | 2021 全年 |

开发期动量继续因 2018-04 的 000063 缺下月末价整段停止。这次重核即使字节一致，也不把开发期动量改成可评价。

## 若许可允许机间分发

A 默认走上面的重建，不主动把原文件外传。

若数据许可允许双方电脑之间传递原批次：可以打包 `data/raw/<snapshot_id>/`，并附上仓库里已经提交的那份 `batch_summary.json`。
接收方先按摘要核每文件的行数和 `raw_sha256`，再比内容。打包文件不进 Git。

## 不做什么

不解封 GATE-2025。不扩 GATE-UNIVERSE。不把原始行情提交进 Git。
不填停牌或缺价。不缩短 120 日窗口。不宣布第二周业务验收。
不把验证期或稳定期的数字当成挑选因子的依据。不以无行情自动证明停牌。

## 验收

优先四批在本机重建（或经摘要校验过的分发副本）与已提交 summary 的逐文件 sha256 和行数一致，或者差异被单独写明。
上面四块缺口仍在，没有被填平。结果写回协作板或短证据文档。
完成前闸门保持关闭。开发期动量继续因 2018-04 缺价整段停止。
