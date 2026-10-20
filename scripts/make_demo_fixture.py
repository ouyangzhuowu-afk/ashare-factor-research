"""仅生成可手算的模拟夹具；不访问网络、不调用行情接口。"""

import csv
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLUMNS = "stock_id,signal_month,asof_date,price_date,close_raw,close_adjusted,market_cap,cap_type,eligible,exclusion_reason,source,snapshot_id".split(",")


def main():
    dates = ["2017-12-29", "2018-01-31", "2018-02-28", "2018-03-30"]
    rates = [Decimal(x) for x in ["0.05", "0.02", "0", "-0.01", "-0.02"]]
    path = ROOT / "tests/fixtures/demo_monthly.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS)
        writer.writeheader()
        for period, date in enumerate(dates):
            for number in range(1, 11):
                price = Decimal(100) * (1 + rates[(number - 1) // 2]) ** period
                writer.writerow(dict(zip(COLUMNS, [f"SIM{number:06d}", date[:7], date, date,
                    str(price), str(price), str(number * 100000000), "float", "true", "",
                    "SIMULATED", "SIM-WEEK1-V1"])))
    print(path)


if __name__ == "__main__":
    main()
