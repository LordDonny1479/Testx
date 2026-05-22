from __future__ import annotations

import pandas as pd

from rgm.calculations import PnlInputs, calculate_pnl


def simulate_price_ladder(
    baseline_units: float,
    base_price: float,
    units_per_case: float,
    cogs_unit: float,
    oi_case: float,
    program_rates_case: float,
    in_store_rebate_case: float,
    inside_rebate_case: float,
    elasticity: float,
    lift_pct: float,
    min_price: float,
    max_price: float,
    step: float,
) -> pd.DataFrame:
    prices = []
    current = min_price
    while current <= max_price + 0.00001:
        prices.append(round(current, 2))
        current += step

    rows = []
    for price in prices:
        if base_price > 0 and price > 0:
            price_response = (price / base_price) ** elasticity
        else:
            price_response = 1
        units = max(baseline_units * price_response * (1 + lift_pct), 0)
        pnl = calculate_pnl(
            PnlInputs(
                units=units,
                retail_price=price,
                units_per_case=units_per_case,
                cogs_unit=cogs_unit,
                oi_case=oi_case,
                program_rates_case=program_rates_case,
                in_store_rebate_case=in_store_rebate_case,
                inside_rebate_case=inside_rebate_case,
            )
        )
        rows.append(
            {
                "price": price,
                "units": units,
                "cases": pnl.cases,
                "gross_sales": pnl.gross_sales,
                "trade_spend": pnl.trade_spend,
                "net_sales": pnl.net_sales,
                "gross_profit": pnl.gross_profit,
                "gross_margin_pct": pnl.gross_margin_pct,
                "trade_rate_pct": pnl.trade_rate_pct,
            }
        )
    return pd.DataFrame(rows)


def pick_best_price(ladder: pd.DataFrame, objective: str) -> pd.Series | None:
    if ladder.empty:
        return None
    if objective == "Maximize gross profit":
        return ladder.loc[ladder["gross_profit"].idxmax()]
    if objective == "Maximize net sales":
        return ladder.loc[ladder["net_sales"].idxmax()]
    if objective == "Maximize units":
        return ladder.loc[ladder["units"].idxmax()]
    return ladder.loc[ladder["gross_profit"].idxmax()]

