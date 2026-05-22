from __future__ import annotations

import math

import pandas as pd


def safe_divide(numerator: float, denominator: float) -> float | None:
    if denominator in (0, None) or pd.isna(denominator):
        return None
    return numerator / denominator


def summarize_market(pos: pd.DataFrame) -> dict[str, float]:
    active_dollar_col = "dollars_active" if "dollars_active" in pos.columns else "dollars_2026"
    active_unit_col = "units_active" if "units_active" in pos.columns else "units_2026"
    dollars_2026 = float(pos["dollars_2026"].sum())
    units_2026 = float(pos["units_2026"].sum())
    dollars_2025 = float(pos["dollars_2025"].sum())
    units_2025 = float(pos["units_2025"].sum())
    active_dollars = float(pos[active_dollar_col].sum())
    active_units = float(pos[active_unit_col].sum())
    return {
        "active_dollars": active_dollars,
        "active_units": active_units,
        "active_avg_price": safe_divide(active_dollars, active_units) or 0,
        "dollars_2026": dollars_2026,
        "units_2026": units_2026,
        "dollars_2025": dollars_2025,
        "units_2025": units_2025,
        "dollar_growth": dollars_2026 - dollars_2025,
        "unit_growth": units_2026 - units_2025,
        "avg_price_2026": safe_divide(dollars_2026, units_2026) or 0,
        "avg_price_2025": safe_divide(dollars_2025, units_2025) or 0,
    }


def summarize_by_mpg(pos: pd.DataFrame) -> pd.DataFrame:
    active_dollar_col = "dollars_active" if "dollars_active" in pos.columns else "dollars_2026"
    active_unit_col = "units_active" if "units_active" in pos.columns else "units_2026"
    active_price_col = "avg_price_active" if "avg_price_active" in pos.columns else "avg_price_2026"
    summary = (
        pos.groupby("mpg_code", dropna=False)
        .agg(
            dollars_active=(active_dollar_col, "sum"),
            units_active=(active_unit_col, "sum"),
            dollars_2026=("dollars_2026", "sum"),
            units_2026=("units_2026", "sum"),
            dollars_2025=("dollars_2025", "sum"),
            units_2025=("units_2025", "sum"),
            avg_price_active=(active_price_col, "mean"),
            banner_count=("Banner", "nunique"),
        )
        .reset_index()
    )
    summary["avg_price_2026"] = summary["dollars_2026"] / summary["units_2026"].replace({0: pd.NA})
    summary["avg_price_2025"] = summary["dollars_2025"] / summary["units_2025"].replace({0: pd.NA})
    summary["dollar_growth"] = summary["dollars_2026"] - summary["dollars_2025"]
    summary["unit_growth"] = summary["units_2026"] - summary["units_2025"]
    summary["dollar_growth_pct"] = summary["dollar_growth"] / summary["dollars_2025"].replace({0: pd.NA})
    summary["unit_growth_pct"] = summary["unit_growth"] / summary["units_2025"].replace({0: pd.NA})
    summary["price_change_pct"] = (
        summary["avg_price_2026"] - summary["avg_price_2025"]
    ) / summary["avg_price_2025"].replace({0: pd.NA})
    return summary.sort_values("dollars_active", ascending=False)


def summarize_by_banner(pos: pd.DataFrame) -> pd.DataFrame:
    active_dollar_col = "dollars_active" if "dollars_active" in pos.columns else "dollars_2026"
    active_unit_col = "units_active" if "units_active" in pos.columns else "units_2026"
    active_price_col = "avg_price_active" if "avg_price_active" in pos.columns else "avg_price_2026"
    summary = (
        pos.groupby("Banner", dropna=False)
        .agg(
            dollars_active=(active_dollar_col, "sum"),
            units_active=(active_unit_col, "sum"),
            dollars_2026=("dollars_2026", "sum"),
            units_2026=("units_2026", "sum"),
            dollars_2025=("dollars_2025", "sum"),
            units_2025=("units_2025", "sum"),
            avg_price_active=(active_price_col, "mean"),
            mpg_count=("mpg_code", "nunique"),
        )
        .reset_index()
    )
    summary["avg_price_2026"] = summary["dollars_2026"] / summary["units_2026"].replace({0: pd.NA})
    summary["avg_price_2025"] = summary["dollars_2025"] / summary["units_2025"].replace({0: pd.NA})
    summary["dollar_growth"] = summary["dollars_2026"] - summary["dollars_2025"]
    summary["unit_growth"] = summary["units_2026"] - summary["units_2025"]
    return summary.sort_values("dollars_active", ascending=False)


def estimate_elasticity(pos: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    working = pos.copy()
    working = working[(working["units_2026"] > 0) & (working["avg_price_2026"] > 0)]
    working["log_units"] = working["units_2026"].map(math.log)
    working["log_price"] = working["avg_price_2026"].map(math.log)

    for keys, group in working.groupby(group_cols, dropna=False):
        if not isinstance(keys, tuple):
            keys = (keys,)
        row = dict(zip(group_cols, keys))
        row["observations"] = len(group)
        row["avg_price"] = group["avg_price_2026"].mean()
        row["avg_units"] = group["units_2026"].mean()

        if len(group) < 4 or group["log_price"].nunique() < 2:
            row["elasticity"] = None
            row["confidence"] = "Low"
        else:
            price_var = group["log_price"].var()
            if price_var == 0 or pd.isna(price_var):
                row["elasticity"] = None
                row["confidence"] = "Low"
            else:
                elasticity = group["log_price"].cov(group["log_units"]) / price_var
                row["elasticity"] = float(elasticity)
                row["confidence"] = "Medium" if len(group) < 10 else "Directional"
        rows.append(row)

    return pd.DataFrame(rows)


def opportunity_ranking(pos: pd.DataFrame) -> pd.DataFrame:
    summary = summarize_by_mpg(pos)
    summary["opportunity_score"] = (
        summary["dollar_growth"].fillna(0)
        + summary["unit_growth"].fillna(0) * summary["avg_price_2026"].fillna(0)
    )
    summary["diagnosis"] = "Stable"
    summary.loc[
        (summary["unit_growth"] < 0) & (summary["avg_price_2026"] > summary["avg_price_2025"]),
        "diagnosis",
    ] = "Price pressure / volume softness"
    summary.loc[
        (summary["unit_growth"] > 0) & (summary["dollar_growth"] > 0),
        "diagnosis",
    ] = "Growth engine"
    summary.loc[
        (summary["dollar_growth"] < 0) & (summary["unit_growth"] < 0),
        "diagnosis",
    ] = "Declining sales and volume"
    summary.loc[
        (summary["unit_growth"] > 0) & (summary["dollar_growth"] < 0),
        "diagnosis",
    ] = "Volume buying with price/mix leakage"
    return summary.sort_values("opportunity_score", ascending=False)


def data_quality_summary(pos: pd.DataFrame | None, costs: pd.DataFrame | None, prices: pd.DataFrame | None) -> pd.DataFrame:
    rows = []
    rows.append(
        {
            "area": "POS",
            "check": "POS rows loaded",
            "status": "Pass" if pos is not None and not pos.empty else "Missing",
            "detail": f"{len(pos):,} rows" if pos is not None else "No POS file loaded",
        }
    )
    rows.append(
        {
            "area": "POS",
            "check": "MPG coverage",
            "status": "Pass" if pos is not None and pos["mpg_code"].notna().all() else "Review",
            "detail": f"{pos['mpg_code'].nunique():,} MPGs" if pos is not None else "No POS file loaded",
        }
    )
    rows.append(
        {
            "area": "COGS",
            "check": "Cost file loaded",
            "status": "Pass" if costs is not None and not costs.empty else "Missing",
            "detail": f"{len(costs):,} rows" if costs is not None else "No COGS file loaded",
        }
    )
    rows.append(
        {
            "area": "Terms",
            "check": "Price list loaded",
            "status": "Pass" if prices is not None and not prices.empty else "Missing",
            "detail": f"{len(prices):,} rows" if prices is not None else "No price list loaded",
        }
    )
    return pd.DataFrame(rows)
