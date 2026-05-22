# Promo Planning Function Spec

## Goal

Create a promo planning workflow for LCL Market that supports:

- banner-specific promo calendars
- merged master promo planner
- pre-event financial simulation
- standalone promo calculator
- volume estimation based on banner, MPG, retail price, promo type, and elasticity
- COGS and trade assumptions pulled by MPG where available

## Product Inspiration

The o9 promotion management model emphasizes:

- connected promotion planning
- pre-event P&L simulation
- recommendation logic for timing, mechanics, and discount depth
- closed-loop post-event evaluation
- visibility into financial, demand, and operational impact

Our Streamlit implementation starts with the commercial and financial pieces first.

## Planning Grain

```text
Scenario x Banner x Week x MPG
```

Each banner calendar is built at this grain, and the master promo planner is the rollup across selected banners.

## POS Year Handling

The POS source includes both 2026 and 2025 dollars and units.

The app keeps three views:

- side-by-side POS: `dollars_2026`, `units_2026`, `dollars_2025`, `units_2025`
- selected-year POS: `dollars_active`, `units_active`, `avg_price_active`
- normalized POS by year: one row per year for audit and filtering

Promo planning baselines use the selected POS year from the sidebar.

## Banner Calendar

Inputs:

- banner
- week
- MPG
- promo type
- support type
- regular retail
- promo retail
- expected lift %
- baseline units
- units per case
- COGS/unit
- list price/case
- customer list price/case
- OI/case
- program rates/case
- in-store rebate/case
- inside rebate/case

Editable fields:

- promo type
- support type
- promo retail
- expected lift %
- units per case
- COGS/unit
- list price/case
- customer list price/case
- OI/case
- program rates/case
- in-store rebate/case
- inside rebate/case

Locked/default fields:

- banner
- week
- month
- MPG
- regular retail
- baseline units

## Master Promo Planner

The master planner rolls up all selected banner calendars by:

```text
Week x MPG
```

Outputs:

- number of banners
- baseline units
- planned units
- incremental units
- retail sales
- TH net sales
- trade spend
- COGS
- TH gross profit
- retailer gross profit
- TH GM%
- retailer GM%
- trade %

## Financial Logic

### Consumer / Retailer Sales

```text
consumer_sales = planned_units * promo_retail
```

### Tim Hortons Gross Sales

```text
th_gross_sales = planned_cases * list_price_case
```

If list price is unavailable, customer list price is used.

### Trade Spend

```text
trade_spend = planned_cases * (OI + program_rates + applicable_rebate)
```

Rebate applicability depends on promo type.

### Tim Hortons Net Sales

```text
th_net_sales = th_gross_sales - trade_spend
```

### Tim Hortons Gross Profit

```text
cogs = planned_units * cogs_unit
th_gross_profit = th_net_sales - cogs
th_gm_pct = th_gross_profit / th_net_sales
```

### Retailer Gross Margin

```text
retailer_net_cost_case = customer_list_price_case - trade_per_case
retailer_net_cost_unit = retailer_net_cost_case / units_per_case
retailer_gross_profit = consumer_sales - (planned_units * retailer_net_cost_unit)
retailer_gm_pct = retailer_gross_profit / consumer_sales
```

### Trade Rate

```text
trade_pct = trade_spend / th_gross_sales
```

## Volume Estimator

The estimator uses:

- baseline units from selected banner, MPG, and reference week
- observed base retail
- promo retail
- elasticity
- promo type default lift
- banner response multiplier

Formula:

```text
price_response = (promo_retail / base_price) ^ elasticity
estimated_units = baseline_units * price_response * (1 + promo_type_lift) * banner_multiplier
```

This is directional, not yet a production-grade forecast model.

## Calculator Source Defaults and Overrides

The promo calculator auto-fills available source-backed assumptions by selected MPG:

- units per case
- COGS/unit
- list price/case
- customer list/case
- OI/case
- program rates/case
- in-store rebate/case
- inside rebate/case

Users can overwrite any field to test alternate scenarios. The `Reset to source values` button restores the currently selected MPG's file-backed defaults.

## Current Limitations

- scenario saves are not persistent yet
- promo lift defaults are generic
- promo history is not loaded yet
- COGS and price-list matching depend on MPG coverage
- no cannibalization or halo logic yet
- no supply feasibility checks yet

## Next Enhancements

1. Add scenario save/load using a database or downloadable scenario file.
2. Add promo history upload and post-event evaluation.
3. Replace generic lift assumptions with learned lift by banner, MPG, promo type, and depth.
4. Add optimization recommendations for price point and promo mechanic.
5. Add business guardrails for TH GM%, retailer GM%, trade %, and ROI.
