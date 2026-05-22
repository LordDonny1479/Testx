from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PnlInputs:
    units: float
    retail_price: float
    units_per_case: float
    cogs_unit: float
    oi_case: float
    program_rates_case: float
    in_store_rebate_case: float
    inside_rebate_case: float


@dataclass(frozen=True)
class PnlOutputs:
    cases: float
    gross_sales: float
    trade_spend: float
    net_sales: float
    cogs: float
    gross_profit: float
    gross_margin_pct: float | None
    trade_rate_pct: float | None


def calculate_pnl(inputs: PnlInputs) -> PnlOutputs:
    cases = inputs.units / inputs.units_per_case if inputs.units_per_case else 0
    gross_sales = inputs.units * inputs.retail_price
    trade_spend = cases * (
        inputs.oi_case
        + inputs.program_rates_case
        + inputs.in_store_rebate_case
        + inputs.inside_rebate_case
    )
    net_sales = gross_sales - trade_spend
    cogs = inputs.units * inputs.cogs_unit
    gross_profit = net_sales - cogs
    gross_margin_pct = gross_profit / net_sales if net_sales else None
    trade_rate_pct = trade_spend / gross_sales if gross_sales else None
    return PnlOutputs(
        cases=cases,
        gross_sales=gross_sales,
        trade_spend=trade_spend,
        net_sales=net_sales,
        cogs=cogs,
        gross_profit=gross_profit,
        gross_margin_pct=gross_margin_pct,
        trade_rate_pct=trade_rate_pct,
    )


def apply_lift(baseline_units: float, lift_pct: float) -> tuple[float, float]:
    incremental_units = baseline_units * lift_pct
    return incremental_units, baseline_units + incremental_units

