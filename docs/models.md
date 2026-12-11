# Model notes

Every variant below was backtested over 2023Q3 to 2025Q2 and
logged to MLflow (experiment `rent-backtest`, local `mlflow.db`). Regenerate with
`python -m rentmodel.train`. The final test period has not been used.

Rows compared: the 2,412 municipality-quarters scored by **every** variant.

**Selection rule**: among variants whose weighted MAPE is no worse than the last-value baseline's,
the lowest MAPE; a more complex variant must beat a simpler one by more than 0.05 points to be
preferred. The first version of the rule only *checked* the weighted MAPE after picking the
lowest MAPE. That run picked `shrinkage_k10_flat` (MAPE 7.36%), whose weighted MAPE (4.74%) is
worse than last value's (4.56%), so the check became a filter. I made that change after seeing the
results. Many variants were tried on the same backtest, so the winner's numbers are somewhat
optimistic, and the differences among the top variants (about 0.1 points) are within noise; the
held-out final test is what measures the choice.

**Chosen: `shrinkage_k10_trend`.**

## All variants, best first

| model | n | mae_eur | mape_pct | weighted_mape_pct | bias_pct |
|---|---|---|---|---|---|
| shrinkage_k10_flat | 2,412 | 52.36 | 7.36 | 4.74 | -1.36 |
| shrinkage_k20_flat | 2,412 | 53.19 | 7.45 | 4.75 | -1.25 |
| gb_squared | 2,412 | 52.24 | 7.49 | 4.31 | 0.60 |
| shrinkage_k10_trend | 2,412 | 52.95 | 7.51 | 4.53 | -0.71 |
| gb_d2_i200 | 2,412 | 52.72 | 7.55 | 4.31 | 0.57 |
| shrinkage_k0_flat | 2,412 | 53.29 | 7.55 | 4.77 | -1.49 |
| gb_d4_i100 | 2,412 | 52.74 | 7.56 | 4.40 | 0.54 |
| gb_d3_i100 | 2,412 | 52.78 | 7.56 | 4.31 | 0.63 |
| gb_d2_i100 | 2,412 | 52.80 | 7.57 | 4.21 | 0.68 |
| gb_d2_i400 | 2,412 | 52.94 | 7.58 | 4.37 | 0.45 |
| gb_d4_i200 | 2,412 | 53.05 | 7.59 | 4.54 | 0.37 |
| gb_no_population | 2,412 | 53.12 | 7.59 | 4.35 | 0.44 |
| gb_d3_i200 | 2,412 | 53.13 | 7.60 | 4.43 | 0.39 |
| gb_d4_i400 | 2,412 | 53.25 | 7.61 | 4.55 | 0.30 |
| shrinkage_k20_trend | 2,412 | 53.80 | 7.61 | 4.54 | -0.60 |
| gb_d3_i400 | 2,412 | 53.35 | 7.62 | 4.60 | 0.32 |
| shrinkage_k0_trend | 2,412 | 53.76 | 7.67 | 4.55 | -0.84 |
| gb_sqrt_weight | 2,412 | 53.88 | 7.73 | 4.43 | 0.51 |
| shrinkage_k40_flat | 2,412 | 55.68 | 7.77 | 4.82 | -1.08 |
| shrinkage_k40_trend | 2,412 | 56.28 | 7.94 | 4.61 | -0.43 |
| shrinkage_k80_flat | 2,412 | 60.24 | 8.38 | 4.96 | -0.85 |
| shrinkage_k80_trend | 2,412 | 60.79 | 8.56 | 4.76 | -0.19 |
| last_value | 2,412 | 63.44 | 9.09 | 4.56 | -0.10 |
| last_year_scaled | 2,412 | 68.89 | 10.02 | 5.55 | 0.91 |

## Chosen model against last value, by size

Size is the number of contracts in the origin quarter.

| model | size | n | mae_eur | mape_pct | weighted_mape_pct | bias_pct |
|---|---|---|---|---|---|---|
| last_value | <10 | 418 | 93.01 | 14.53 | 14.30 | 0.82 |
| last_value | 10-29 | 906 | 75.73 | 10.69 | 10.07 | -0.29 |
| last_value | 30-99 | 696 | 43.24 | 6.17 | 5.75 | -0.17 |
| last_value | 100+ | 391 | 39.30 | 4.74 | 3.53 | -0.46 |
| shrinkage_k10_trend | <10 | 418 | 73.91 | 11.36 | 11.29 | 0.04 |
| shrinkage_k10_trend | 10-29 | 906 | 63.19 | 8.84 | 8.31 | -0.89 |
| shrinkage_k10_trend | 30-99 | 696 | 36.73 | 5.27 | 4.96 | -0.64 |
| shrinkage_k10_trend | 100+ | 391 | 35.66 | 4.27 | 3.90 | -1.18 |

## Consistency

In 7 of 8 backtest quarters `shrinkage_k10_trend` has a lower MAPE than last value.

## Models

- **shrinkage**: no fitting. The municipality's contract-weighted rent over 4 quarters, pulled
  toward its comarca's level with `k` pseudo-contracts, optionally times the Catalonia-wide change
  of the last quarter.
- **gb**: scikit-learn `HistGradientBoostingRegressor`, refitted at every origin on all earlier
  forecasts whose outcome was already known. It predicts the log change from the last published
  rent to the next quarter's rent, so it can only correct the baseline, not replace it. Features
  are in `src/rentmodel/features.py` (lags, age of the last rent, contracts, comarca level,
  province and market growth, population, quarter).

## Prediction intervals

80% intervals for `shrinkage_k10_trend`, by split conformal calibration: the interval for a target quarter
uses only the log errors of the same model over the previous 8 target quarters, in the same size
bucket. Scored on 2024Q1 to 2025Q2, the quarters that have a full
calibration window ahead of them. Coverage should be near 80%.

| size bucket | n | coverage_pct | mean_width_pct |
|---|---|---|---|
| all | 2,010 | 77.36 | 25.40 |
| <10 | 482 | 81.33 | 40.08 |
| 10-29 | 713 | 77.56 | 27.30 |
| 30-99 | 527 | 78.56 | 17.07 |
| 100+ | 288 | 68.06 | 11.35 |

Coverage is a little under the 80% target overall (the interval is calibrated on past errors, and
errors in the largest municipalities were larger in the scored quarters than in the window before
them), and clearly under for municipalities with 100 or more contracts. Not tuned further.
