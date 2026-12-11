# Evaluation

Rolling-origin backtest of the baselines, targets 2023Q3 to 2025Q2 (8
quarters). For each target quarter the model sees only earlier quarters. The final test period
(2025Q3 to 2026Q2) has not been used. Regenerate with `python -m rentmodel.evaluate`.

Models are compared on the **same rows**: municipality-quarters where every model produced a
forecast and a rent was published. Errors are in euros per month, percentages are absolute
percentage errors. `weighted_mape_pct` weights each municipality by its contracts in the target
quarter, so it tracks where most contracts are. `bias_pct` is the mean signed error (positive:
forecasts too high).

Baselines: **last_value** (latest published rent), **last_year_scaled** (same quarter a year
before, times the Catalonia-wide change since).

## Overall

| model | n | mae_eur | mape_pct | weighted_mape_pct | bias_pct |
|---|---|---|---|---|---|
| last_value | 2,412 | 63.44 | 9.09 | 4.56 | -0.10 |
| last_year_scaled | 2,412 | 68.89 | 10.02 | 5.55 | 0.91 |

## By size of the municipality

Size is the number of contracts in the origin quarter (known at forecast time).

| model | size | n | mae_eur | mape_pct | weighted_mape_pct | bias_pct |
|---|---|---|---|---|---|---|
| last_value | <10 | 418 | 93.01 | 14.53 | 14.30 | 0.82 |
| last_value | 10-29 | 906 | 75.73 | 10.69 | 10.07 | -0.29 |
| last_value | 30-99 | 696 | 43.24 | 6.17 | 5.75 | -0.17 |
| last_value | 100+ | 391 | 39.30 | 4.74 | 3.53 | -0.46 |
| last_year_scaled | <10 | 418 | 99.78 | 15.69 | 15.42 | 2.18 |
| last_year_scaled | 10-29 | 906 | 80.56 | 11.61 | 10.94 | 0.29 |
| last_year_scaled | 30-99 | 696 | 49.60 | 7.17 | 6.69 | 1.03 |
| last_year_scaled | 100+ | 391 | 43.27 | 5.34 | 4.54 | 0.83 |

## By province

| model | province | n | mae_eur | mape_pct | weighted_mape_pct | bias_pct |
|---|---|---|---|---|---|---|
| last_value | Barcelona | 1,371 | 71.76 | 9.27 | 4.27 | -0.13 |
| last_value | Girona | 448 | 70.06 | 10.43 | 7.11 | 0.32 |
| last_value | Lleida | 211 | 39.09 | 8.09 | 4.35 | 0.13 |
| last_value | Tarragona | 382 | 39.26 | 7.41 | 4.38 | -0.59 |
| last_year_scaled | Barcelona | 1,371 | 77.56 | 10.13 | 5.37 | 1.20 |
| last_year_scaled | Girona | 448 | 71.33 | 10.73 | 6.84 | 0.73 |
| last_year_scaled | Lleida | 211 | 40.75 | 8.68 | 5.10 | 0.50 |
| last_year_scaled | Tarragona | 382 | 50.43 | 9.52 | 5.79 | 0.34 |

## By target quarter

| model | target | n | mae_eur | mape_pct | weighted_mape_pct | bias_pct |
|---|---|---|---|---|---|---|
| last_value | 2023Q3 | 294 | 64.52 | 9.59 | 4.70 | 0.11 |
| last_value | 2023Q4 | 309 | 63.95 | 9.46 | 4.46 | -0.68 |
| last_value | 2024Q1 | 309 | 56.48 | 8.43 | 3.66 | -0.77 |
| last_value | 2024Q2 | 310 | 69.76 | 10.40 | 6.32 | 3.18 |
| last_value | 2024Q3 | 290 | 59.77 | 7.97 | 3.52 | -3.00 |
| last_value | 2024Q4 | 295 | 68.53 | 9.37 | 4.56 | -0.04 |
| last_value | 2025Q1 | 305 | 62.86 | 9.06 | 4.46 | 1.43 |
| last_value | 2025Q2 | 300 | 61.61 | 8.38 | 4.92 | -1.20 |
| last_year_scaled | 2023Q3 | 294 | 69.56 | 10.39 | 4.49 | 5.24 |
| last_year_scaled | 2023Q4 | 309 | 63.79 | 9.99 | 4.02 | 4.43 |
| last_year_scaled | 2024Q1 | 309 | 63.54 | 9.48 | 3.90 | 3.13 |
| last_year_scaled | 2024Q2 | 310 | 79.64 | 12.35 | 8.36 | 7.90 |
| last_year_scaled | 2024Q3 | 290 | 65.87 | 9.00 | 4.63 | -2.79 |
| last_year_scaled | 2024Q4 | 295 | 61.84 | 8.53 | 5.42 | -2.79 |
| last_year_scaled | 2025Q1 | 305 | 62.18 | 8.89 | 6.40 | -0.81 |
| last_year_scaled | 2025Q2 | 300 | 84.53 | 11.41 | 7.79 | -7.45 |

## Coverage

How many municipality-quarters in the backtest window have a published rent, and how many each
model scored. A model that does not forecast a municipality (no earlier rent, or no rent a year
earlier) is not penalised in the tables above, which use the common rows; this table shows what
it leaves out.

| model | targets_with_actual | scored | share_scored_pct |
|---|---|---|---|
| last_value | 2685 | 2668 | 99.37 |
| last_year_scaled | 2685 | 2412 | 89.83 |

## Caveats

- A rent exists only when the municipality has 10 or more contracts, so only those are scored.
  Small municipalities are not evaluated at all, and nothing here says how a model does on them.
- The 2026Q1 rents recovered from cumulative rows are all in the final test period, not here.
