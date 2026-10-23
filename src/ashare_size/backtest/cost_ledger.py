"""教学现金账本：允许现金、权重漂移、停牌和费用；不是实盘撮合器。"""

from dataclasses import dataclass
import math


def _number(value, name, nonnegative=True):
    if isinstance(value, bool):
        raise ValueError(f"{name}不是数值")
    try:
        value = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name}不是数值") from exc
    if not math.isfinite(value) or (nonnegative and value < 0):
        raise ValueError(f"{name}必须是有限非负数")
    return value


@dataclass
class RebalanceResult:
    quantities: dict
    cash: float
    trades: list
    audit: dict


def rebalance(*, quantities, cash, prices, target_weights, tradable, cost_bps=10):
    """按费用后资产的目标权重成交；先卖后买，现金不足时同比缩小买单。

    仅教学：连续份额、无手数限制，单一综合单边费用；调用方明确提供可成交状态。
    停牌持仓保留，无法成交导致偏离目标，如实记录，不重新分配被阻止股票的权重。
    """
    cash = _number(cash, "现金")
    bps = _number(cost_bps, "单边基点")
    if bps >= 10000:
        raise ValueError("单边费率必须小于100%")
    fee_rate = bps / 10000
    q = {s: _number(v, "份额") for s, v in quantities.items()}
    weights = {s: _number(v, "目标权重") for s, v in target_weights.items()}
    if sum(weights.values()) > 1 + 1e-12:
        raise ValueError("目标权重不能超过1或使用杠杆")
    stocks = sorted(set(q) | set(weights))
    if any(not isinstance(s, str) or not s for s in stocks):
        raise ValueError("股票代码必须为非空字符串")
    p = {s: _number(prices.get(s), f"{s}估值价格") for s in stocks}
    if any(v <= 0 for v in p.values()):
        raise ValueError("持仓和目标股票必须有正估值价格，不能按0删除")
    if any(type(tradable.get(s)) is not bool for s in stocks):
        raise ValueError("必须显式提供每只股票的布尔可成交状态")
    values = {s: q.get(s, 0) * p[s] for s in stocks}
    equity = cash + sum(values.values())
    if equity <= 0:
        raise ValueError("期初资产必须为正")
    # 求费用后净资产V：V + c*sum(|w_i*V-current_i|)=E。
    # 未成交约束会使实际费用低于理想费用，实际账本以成交结果为准。
    left, right = 0.0, equity
    for _ in range(100):
        mid = (left + right) / 2
        estimate = mid + fee_rate * sum(abs(weights.get(s, 0)*mid-values[s]) for s in stocks)
        if estimate > equity:
            right = mid
        else:
            left = mid
    target_equity = (left + right) / 2
    desired = {s: weights.get(s, 0)*target_equity-values[s] for s in stocks}
    tolerance = max(1e-12, equity*1e-12)
    rows = {s: {"stock_id": s, "desired_notional": desired[s], "signed_filled_notional": 0.0,
                "fee": 0.0, "status": "no_trade", "pre_value": values[s],
                "pre_weight": values[s]/equity, "target_weight": weights.get(s, 0)} for s in stocks}
    for s in stocks:
        if abs(desired[s]) > tolerance and not tradable[s]:
            rows[s]["status"] = "unfilled_not_tradable"
        if desired[s] < -tolerance and tradable[s]:
            sold = min(-desired[s], values[s])
            fee = sold*fee_rate
            q[s] = max(0, q.get(s, 0)-sold/p[s])
            cash += sold-fee
            rows[s].update(signed_filled_notional=-sold, fee=fee, status="filled")
    needs = {s: desired[s] for s in stocks if desired[s] > tolerance and tradable[s]}
    required = sum(needs.values())*(1+fee_rate)
    scale = min(1.0, cash/required) if required > 0 else 0.0
    for s, requested in needs.items():
        bought = requested*scale
        fee = bought*fee_rate
        cash -= bought+fee
        q[s] = q.get(s, 0)+bought/p[s]
        rows[s].update(signed_filled_notional=bought, fee=fee,
                       status="filled" if scale >= 1-1e-12 else "partial_cash_limit")
    if cash < -tolerance:
        raise ArithmeticError("现金出现透支")
    cash = max(0.0, cash)
    fees = sum(x["fee"] for x in rows.values())
    ending = cash+sum(q.get(s, 0)*p[s] for s in stocks)
    residual = ending-(equity-fees)
    if abs(residual) > tolerance*10:
        raise ArithmeticError("现金与持仓账本不守恒")
    for s in stocks:
        rows[s]["post_value"] = q.get(s, 0)*p[s]
        rows[s]["post_weight"] = rows[s]["post_value"]/ending
    return RebalanceResult(q, cash, list(rows.values()), {
        "pre_equity": equity, "post_equity": ending, "fees": fees,
        "cost_bps": bps, "turnover_two_way": sum(abs(x["signed_filled_notional"]) for x in rows.values())/equity,
        "cash": cash, "conservation_residual": residual,
        "assumptions": "SIMULATED continuous shares; caller-supplied tradability; no tax/lot/impact model",
    })
