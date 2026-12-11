# Final test

Run once on 2026-12-11 (code at commit `cd2637e`), on the held-out quarters
2025Q3 to 2026Q2, which were not used to choose or tune anything. The
model, `shrinkage_k10_trend`, was fixed beforehand in [models.md](models.md); the baselines are the same as
in the backtest. The script refuses to overwrite this file.

Rows compared are municipality-quarters where every model produced a forecast and a rent was
published. The rents of 2026Q1 were missing at the source for 222 municipalities and were derived
from cumulative rows ([DATA.md](DATA.md)); the second table repeats the test **without** any
derived rent, as target or as input.

## Overall

| model | n | mae_eur | mape_pct | weighted_mape_pct | bias_pct |
|---|---|---|---|---|---|
| last_value | 1,109 | 65.86 | 8.96 | 4.21 | -0.15 |
| last_year_scaled | 1,109 | 69.22 | 9.19 | 4.38 | 1.18 |
| shrinkage_k10_trend | 1,109 | 55.40 | 7.39 | 3.70 | -0.55 |

`shrinkage_k10_trend` has a lower MAPE than last value in 4 of 4 quarters.

## Without the derived 2026Q1 rents

| model | n | mae_eur | mape_pct | weighted_mape_pct | bias_pct |
|---|---|---|---|---|---|
| last_value | 896 | 68.69 | 9.34 | 4.01 | -0.33 |
| last_year_scaled | 896 | 71.62 | 9.53 | 4.34 | 1.61 |
| shrinkage_k10_trend | 896 | 57.28 | 7.64 | 3.52 | -0.88 |

## By size of the municipality (contracts in the origin quarter)

| model | size | n | mae_eur | mape_pct | weighted_mape_pct | bias_pct |
|---|---|---|---|---|---|---|
| last_value | <10 | 166 | 99.02 | 14.25 | 13.49 | 0.05 |
| last_value | 10-29 | 466 | 75.13 | 10.07 | 9.34 | 0.01 |
| last_value | 30-99 | 314 | 48.06 | 6.72 | 6.90 | 0.08 |
| last_value | 100+ | 163 | 39.86 | 4.74 | 2.79 | -1.27 |
| last_year_scaled | <10 | 166 | 101.70 | 14.38 | 13.75 | 1.19 |
| last_year_scaled | 10-29 | 466 | 83.38 | 10.84 | 10.25 | 1.69 |
| last_year_scaled | 30-99 | 314 | 45.89 | 6.30 | 6.64 | 0.76 |
| last_year_scaled | 100+ | 163 | 40.57 | 4.76 | 2.98 | 0.51 |
| shrinkage_k10_trend | <10 | 166 | 79.43 | 11.35 | 10.91 | -1.20 |
| shrinkage_k10_trend | 10-29 | 466 | 63.72 | 8.31 | 7.72 | -0.41 |
| shrinkage_k10_trend | 30-99 | 314 | 40.58 | 5.58 | 5.86 | -0.15 |
| shrinkage_k10_trend | 100+ | 163 | 35.71 | 4.23 | 2.59 | -1.04 |

## By target quarter

| model | target | n | mae_eur | mape_pct | weighted_mape_pct | bias_pct |
|---|---|---|---|---|---|---|
| last_value | 2025Q3 | 293 | 66.16 | 9.36 | 4.47 | 0.04 |
| last_value | 2025Q4 | 283 | 67.70 | 9.15 | 3.99 | -1.70 |
| last_value | 2026Q1 | 246 | 55.61 | 7.56 | 4.31 | 2.24 |
| last_value | 2026Q2 | 287 | 72.51 | 9.58 | 4.05 | -0.86 |
| last_year_scaled | 2025Q3 | 293 | 70.68 | 9.67 | 4.82 | 1.67 |
| last_year_scaled | 2025Q4 | 283 | 68.79 | 8.86 | 3.87 | 0.04 |
| last_year_scaled | 2026Q1 | 246 | 60.82 | 8.03 | 3.93 | 1.49 |
| last_year_scaled | 2026Q2 | 287 | 75.34 | 10.03 | 4.92 | 1.53 |
| shrinkage_k10_trend | 2025Q3 | 293 | 52.55 | 7.65 | 3.63 | 1.43 |
| shrinkage_k10_trend | 2025Q4 | 283 | 54.90 | 6.99 | 3.41 | -1.25 |
| shrinkage_k10_trend | 2026Q1 | 246 | 49.72 | 6.52 | 3.44 | 0.93 |
| shrinkage_k10_trend | 2026Q2 | 287 | 63.70 | 8.27 | 4.36 | -3.12 |

## Coverage of the forecasts

| model | targets_with_actual | scored | share_scored_pct |
|---|---|---|---|
| last_value | 1215 | 1208 | 99.42 |
| last_year_scaled | 1215 | 1109 | 91.28 |
| shrinkage_k10_trend | 1215 | 1208 | 99.42 |

## 80% intervals

Walk-forward conformal intervals for `shrinkage_k10_trend`, calibrated each quarter on its own errors over the
previous 8 quarters. Target coverage 80%.

| size bucket | n | coverage_pct | mean_width_pct |
|---|---|---|---|
| all | 1,208 | 81.29 | 25.76 |
| <10 | 246 | 81.71 | 39.36 |
| 10-29 | 485 | 81.24 | 28.86 |
| 30-99 | 314 | 79.30 | 16.84 |
| 100+ | 163 | 84.66 | 13.20 |
