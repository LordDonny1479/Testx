from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


PROMO_TYPE_LIFT_DEFAULTS = {
    "Regular": 0.00,
    "TPR": 0.08,
    "ISF": 0.12,
    "Inside": 0.20,
    "Front": 0.35,
    "Feature": 0.25,
    "Display": 0.30,
    "Feature + Display": 0.45,
}


PROMO_TYPE_REBATE_RULES = {
    "Regular": {"in_store": False, "inside": False},
    "TPR": {"in_store": True, "inside": False},
    "ISF": {"in_store": True, "inside": False},
    "Inside": {"in_store": False, "inside": True},
    "Front": {"in_store": True, "inside": False},
    "Feature": {"in_store": True, "inside": False},
    "Display": {"in_store": True, "inside": False},
    "Feature + Display": {"in_store": True, "inside": False},
}


@dataclass(frozen=True)
class PromoFinancialInputs:
    baseline_units: float
    regular_retail: float
    promo_retail: float
    lift_pct: float
    units_per_case: float
    cogs_unit: float
    list_price_case: float
    customer_list_price_case: float
    oi_case: float
    program_rates_case: float
    in_store_rebate_case: float
    inside_rebate_case: float
    promo_type: str


@dataclass(frozen=True)
class PromoFinancialOutputs:
    planned_units: float
    incremental_units: float
    planned_cases: float
    consumer_sales: float
    th_gross_sales: float
    trade_spend: float
    th_net_sales: float
    cogs: float
    th_gross_profit: float
    th_gm_pct: float | None
    trade_pct: float | None
    retailer_net_cost_case: float
    retailer_net_cost_unit: float
    retailer_gross_profit: float
    retailer_gm_pct: float | None


def safe_divide(numerator: float, denominator: float) -> float | None:
    if denominator == 0 or pd.isna(denominator):
        return None
    return numerator / denominator


def coerce_number(value: object, default: float = 0.0) -> float:
    try:
        if value is None or pd.isna(value):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def find_best_column(columns: list[str], include_any: list[str], include_all: list[str] | None = None) -> str | None:
    include_all = include_all or []
    normalized = [(col, col.upper()) for col in columns]
    for col, upper in normalized:
        if include_all and not all(token.upper() in upper for token in include_all):
            continue
        if any(token.upper() in upper for token in include_any):
            return col
    return None


def build_financial_defaults(costs: pd.DataFrame | None, prices: pd.DataFrame | None) -> pd.DataFrame:
    frames = []

    if costs is not None and not costs.empty and "mpg_code" in costs.columns:
        cost_cols = list(costs.columns)
        cogs_unit_col = (
            find_best_column(cost_cols, ["(UNITS)", "UNIT COGS", "TL COGS"])
            or find_best_column(cost_cols, ["COGS"], ["UNIT"])
        )
        cogs_case_col = (
            find_best_column(cost_cols, ["(CASES)", "CASE COGS", "TOTAL WEIGHTED"], ["CASE"])
            or find_best_column(cost_cols, ["COGS"], ["CASE"])
        )
        units_per_case_col = find_best_column(cost_cols, ["UNITS PER CASE", "CASE PACK", "CASE"])

        grouped_costs = costs.groupby("mpg_code", dropna=False).agg("mean", numeric_only=True).reset_index()
        cost_defaults = pd.DataFrame({"mpg_code": grouped_costs["mpg_code"]})
        cost_defaults["cogs_unit"] = grouped_costs[cogs_unit_col] if cogs_unit_col in grouped_costs else 0.0
        cost_defaults["cogs_case"] = grouped_costs[cogs_case_col] if cogs_case_col in grouped_costs else 0.0
        if "case_pack" in grouped_costs:
            cost_defaults["units_per_case"] = grouped_costs["case_pack"]
        elif units_per_case_col in grouped_costs:
            cost_defaults["units_per_case"] = grouped_costs[units_per_case_col]
        else:
            cost_defaults["units_per_case"] = 1.0
        cost_defaults["units_per_case"] = cost_defaults["units_per_case"].replace({0: pd.NA}).fillna(1)
        derived_cogs_unit = cost_defaults["cogs_case"].div(cost_defaults["units_per_case"]).fillna(0.0)
        cost_defaults["cogs_unit"] = cost_defaults["cogs_unit"].where(
            cost_defaults["cogs_unit"].fillna(0).ne(0),
            derived_cogs_unit,
        )
        frames.append(cost_defaults)

    if prices is not None and not prices.empty and "mpg_code" in prices.columns:
        price_defaults = prices.groupby("mpg_code", dropna=False).agg("mean", numeric_only=True).reset_index()
        wanted = {
            "Sch 3 List Price": "list_price_case",
            "Customer List Price": "customer_list_price_case",
            "OI": "oi_case",
            "Warehouse Allowance": "warehouse_allowance_case",
            "VIP Cost Unification": "vip_case",
            "Strategic Acceleration": "strategic_acceleration_case",
            "Program 4 ($)": "program4_case",
            "In Store Rebate": "in_store_rebate_case",
            "Inside Rebate": "inside_rebate_case",
            "Net Price": "net_price_case",
            "In Store Net Price": "in_store_net_price_case",
        }
        renamed = pd.DataFrame({"mpg_code": price_defaults["mpg_code"]})
        for source_col, target_col in wanted.items():
            renamed[target_col] = price_defaults[source_col] if source_col in price_defaults else 0.0
        renamed["program_rates_case"] = (
            renamed["warehouse_allowance_case"].fillna(0)
            + renamed["vip_case"].fillna(0)
            + renamed["strategic_acceleration_case"].fillna(0)
            + renamed["program4_case"].fillna(0)
        )
        frames.append(renamed)

    if not frames:
        return pd.DataFrame()

    defaults = frames[0]
    for frame in frames[1:]:
        defaults = defaults.merge(frame, on="mpg_code", how="outer")

    fill_cols = [
        "cogs_unit",
        "cogs_case",
        "units_per_case",
        "list_price_case",
        "customer_list_price_case",
        "oi_case",
        "program_rates_case",
        "in_store_rebate_case",
        "inside_rebate_case",
        "net_price_case",
        "in_store_net_price_case",
    ]
    for col in fill_cols:
        if col not in defaults:
            defaults[col] = 0.0
        defaults[col] = pd.to_numeric(defaults[col], errors="coerce").fillna(0.0)

    defaults["units_per_case"] = defaults["units_per_case"].replace({0: pd.NA}).fillna(1)
    derived_cogs_unit = defaults["cogs_case"].div(defaults["units_per_case"]).fillna(0.0)
    defaults["cogs_unit"] = defaults["cogs_unit"].where(defaults["cogs_unit"].ne(0), derived_cogs_unit)
    defaults["list_price_case"] = defaults["list_price_case"].where(
        defaults["list_price_case"].ne(0),
        defaults["customer_list_price_case"],
    )
    defaults["customer_list_price_case"] = defaults["customer_list_price_case"].where(
        defaults["customer_list_price_case"].ne(0),
        defaults["list_price_case"],
    )
    return defaults


def calculate_promo_financials(inputs: PromoFinancialInputs) -> PromoFinancialOutputs:
    lift_pct = coerce_number(inputs.lift_pct)
    baseline_units = coerce_number(inputs.baseline_units)
    planned_units = max(baseline_units * (1 + lift_pct), 0)
    incremental_units = planned_units - baseline_units
    units_per_case = coerce_number(inputs.units_per_case, 1.0) or 1.0
    planned_cases = planned_units / units_per_case

    consumer_sales = planned_units * coerce_number(inputs.promo_retail)
    th_gross_sales = planned_cases * coerce_number(
        inputs.list_price_case or inputs.customer_list_price_case
    )

    rules = PROMO_TYPE_REBATE_RULES.get(inputs.promo_type, {"in_store": True, "inside": False})
    in_store_rebate = coerce_number(inputs.in_store_rebate_case) if rules["in_store"] else 0.0
    inside_rebate = coerce_number(inputs.inside_rebate_case) if rules["inside"] else 0.0

    trade_case = coerce_number(inputs.oi_case) + coerce_number(inputs.program_rates_case) + in_store_rebate + inside_rebate
    trade_spend = planned_cases * trade_case
    th_net_sales = th_gross_sales - trade_spend
    cogs = planned_units * coerce_number(inputs.cogs_unit)
    th_gross_profit = th_net_sales - cogs

    retailer_net_cost_case = max(coerce_number(inputs.customer_list_price_case or inputs.list_price_case) - trade_case, 0)
    retailer_net_cost_unit = retailer_net_cost_case / units_per_case if units_per_case else 0
    retailer_gross_profit = consumer_sales - (planned_units * retailer_net_cost_unit)

    return PromoFinancialOutputs(
        planned_units=planned_units,
        incremental_units=incremental_units,
        planned_cases=planned_cases,
        consumer_sales=consumer_sales,
        th_gross_sales=th_gross_sales,
        trade_spend=trade_spend,
        th_net_sales=th_net_sales,
        cogs=cogs,
        th_gross_profit=th_gross_profit,
        th_gm_pct=safe_divide(th_gross_profit, th_net_sales),
        trade_pct=safe_divide(trade_spend, th_gross_sales),
        retailer_net_cost_case=retailer_net_cost_case,
        retailer_net_cost_unit=retailer_net_cost_unit,
        retailer_gross_profit=retailer_gross_profit,
        retailer_gm_pct=safe_divide(retailer_gross_profit, consumer_sales),
    )


def build_calendar_seed(
    pos: pd.DataFrame,
    defaults: pd.DataFrame,
    banners: list[str],
    mpgs: list[str],
    weeks: list[int],
) -> pd.DataFrame:
    unit_col = "units_active" if "units_active" in pos.columns else "units_2026"
    price_col = "avg_price_active" if "avg_price_active" in pos.columns else "avg_price_2026"
    filtered = pos[
        pos["Banner"].isin(banners)
        & pos["mpg_code"].isin(mpgs)
        & pos["Week #"].isin(weeks)
    ].copy()
    if filtered.empty:
        return pd.DataFrame()

    calendar = (
        filtered.groupby(["Banner", "Week #", "Month", "mpg_code"], dropna=False)
        .agg(
            baseline_units=(unit_col, "sum"),
            regular_retail=(price_col, "mean"),
            prior_year_units=("units_2025", "sum"),
            prior_year_sales=("dollars_2025", "sum"),
        )
        .reset_index()
    )
    calendar["promo_type"] = "Regular"
    calendar["promo_retail"] = calendar["regular_retail"].round(2)
    calendar["lift_pct"] = 0.0
    calendar["support"] = "None"

    if not defaults.empty:
        calendar = calendar.merge(defaults, on="mpg_code", how="left")

    for col, default in {
        "units_per_case": 1.0,
        "cogs_unit": 0.0,
        "list_price_case": 0.0,
        "customer_list_price_case": 0.0,
        "oi_case": 0.0,
        "program_rates_case": 0.0,
        "in_store_rebate_case": 0.0,
        "inside_rebate_case": 0.0,
    }.items():
        if col not in calendar:
            calendar[col] = default
        calendar[col] = pd.to_numeric(calendar[col], errors="coerce").fillna(default)

    return calendar.sort_values(["Banner", "Week #", "mpg_code"]).reset_index(drop=True)


def simulate_promo_calendar(calendar: pd.DataFrame) -> pd.DataFrame:
    if calendar.empty:
        return calendar
    rows = []
    for _, row in calendar.iterrows():
        outputs = calculate_promo_financials(
            PromoFinancialInputs(
                baseline_units=coerce_number(row.get("baseline_units")),
                regular_retail=coerce_number(row.get("regular_retail")),
                promo_retail=coerce_number(row.get("promo_retail")),
                lift_pct=coerce_number(row.get("lift_pct")),
                units_per_case=coerce_number(row.get("units_per_case"), 1.0),
                cogs_unit=coerce_number(row.get("cogs_unit")),
                list_price_case=coerce_number(row.get("list_price_case")),
                customer_list_price_case=coerce_number(row.get("customer_list_price_case")),
                oi_case=coerce_number(row.get("oi_case")),
                program_rates_case=coerce_number(row.get("program_rates_case")),
                in_store_rebate_case=coerce_number(row.get("in_store_rebate_case")),
                inside_rebate_case=coerce_number(row.get("inside_rebate_case")),
                promo_type=str(row.get("promo_type") or "Regular"),
            )
        )
        output_row = row.to_dict()
        output_row.update(outputs.__dict__)
        rows.append(output_row)
    return pd.DataFrame(rows)


def summarize_master_plan(calendar: pd.DataFrame) -> pd.DataFrame:
    if calendar.empty:
        return calendar
    summary = (
        calendar.groupby(["Week #", "mpg_code"], dropna=False)
        .agg(
            banners=("Banner", "nunique"),
            baseline_units=("baseline_units", "sum"),
            planned_units=("planned_units", "sum"),
            incremental_units=("incremental_units", "sum"),
            consumer_sales=("consumer_sales", "sum"),
            th_net_sales=("th_net_sales", "sum"),
            trade_spend=("trade_spend", "sum"),
            cogs=("cogs", "sum"),
            th_gross_profit=("th_gross_profit", "sum"),
            retailer_gross_profit=("retailer_gross_profit", "sum"),
        )
        .reset_index()
        .sort_values(["Week #", "mpg_code"])
    )
    summary["th_gm_pct"] = summary["th_gross_profit"] / summary["th_net_sales"].replace({0: pd.NA})
    summary["trade_pct"] = summary["trade_spend"] / (summary["th_net_sales"] + summary["trade_spend"]).replace({0: pd.NA})
    summary["retailer_gm_pct"] = summary["retailer_gross_profit"] / summary["consumer_sales"].replace({0: pd.NA})
    return summary


def estimate_volume_from_price(
    baseline_units: float,
    base_price: float,
    promo_price: float,
    elasticity: float,
    promo_type: str,
    banner_multiplier: float,
) -> tuple[float, float]:
    if base_price > 0 and promo_price > 0:
        price_response = (promo_price / base_price) ** elasticity
    else:
        price_response = 1.0
    base_lift = PROMO_TYPE_LIFT_DEFAULTS.get(promo_type, 0.0)
    total_lift = (price_response * (1 + base_lift) * banner_multiplier) - 1
    estimated_units = max(baseline_units * (1 + total_lift), 0)
    return estimated_units, total_lift
