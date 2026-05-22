# V2 Upgrade Plan

## Objective

Move the Streamlit MVP from a simple upload-and-summary app into a practical RGM workbench for Loblaws Market.

## V2 Capabilities

- executive scorecard by banner and MPG
- data quality and crosswalk checks
- price architecture diagnostics
- directional elasticity estimates from observed price and volume
- price ladder simulation
- promo P&L with trade components
- opportunity finder by MPG

## Modeling Grain

Primary grain:

```text
MPG x Banner x Week x Scenario
```

The app should continue to treat `TPM_PACKSIZE_DESC` from POS as the MPG key.

## Near-Term Build Priorities

1. Replace manual P&L inputs with defaults from uploaded cost and price-list files.
2. Build an MPG crosswalk review screen for price list and COGS gaps.
3. Add scenario save/export.
4. Add promo event calendar input.
5. Add post-event analysis once promo history is available.

## Data Still Needed for a Full RGM Product

- promo history with promo type, price point, and display/feature support
- customer shipment or invoice sales if net sales needs to tie to finance
- official trade spend actuals
- approved margin floors and ROI thresholds
- item-to-MPG representative rules for price list rollups

