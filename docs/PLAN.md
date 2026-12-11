# Catalonia Rent Forecast: Plan

Forecast of the average monthly rent per municipality in Catalonia for the next quarter, evaluated honestly against simple baselines, with versioned data, tracked experiments and a prediction API.

## Goal

Given a municipality and a target quarter, return the expected average monthly rent of the new rental contracts, with an uncertainty interval, and show how past forecasts compared with what was later registered.

Skills it demonstrates: tabular ML on panel data, backtesting without leakage, data versioning (DVC), experiment tracking (MLflow), serving a model (FastAPI), uncertainty estimation, honest reporting.

**Constraint:** everything must be free, with no service that asks for a card.

## Data source

Incasòl rental deposit register, "Preu mitjà del lloguer d'habitatges per municipi", Socrata dataset `qww9-bvhh` on `analisi.transparenciacatalunya.cat`. Publisher: Departament de Territori, Habitatge i Transició Ecològica. No key needed:

`https://analisi.transparenciacatalunya.cat/resource/qww9-bvhh.csv?$limit=100000`

Checked on 2026-12-11 (last update by the publisher 2026-11-02):

| Fact | Observed |
|---|---|
| Size | 47,541 rows, about 945 municipalities, 2007 to 2026 |
| Columns | `codi_territorial` (INE code), `nom_territori`, `any`, `periode`, `habitatges` (contracts), `renda` (mean monthly rent, EUR), `tram_preus` |
| 2007 to 2018 | one row per municipality and year only |
| From 2019 | quarterly rows, plus overlapping cumulative periods (Jan-Mar, Jan-Jun, Jan-Sep, Jan-Dec). Only the four disjoint quarters are used. |
| Missing rent | 20,947 rows (44%) have an empty `renda`: it is published only with 10 or more contracts in the quarter (2026Q1 is a publisher gap). See [DATA.md](DATA.md). |
| Coverage | Barcelona has about 7,600 to 7,900 contracts per quarter; small municipalities have a handful or none. |
| Licence | "See Terms of Use" resolves to the Generalitat open licence: reuse and redistribution with attribution (confirmed in phase 0, see DATA.md). The repo still downloads the data instead of committing it. |

### What the data cannot do

There are no property features (size, rooms, type, age). The target is a **municipality-level quarterly average**, not the price of one flat. The README must say this on the first screen.

### Enrichment (phase 0 result)

Comarca and province (Generalitat entities dataset) and yearly population (INE table 29005) both join on the INE code for all 945 municipalities. Household income was not checked. Population is kept only if it improves the backtest.

## Forecast definition

- Series: municipality x quarter, from 2019Q1 (the first quarterly data). Annual rows from 2007 to 2018 are used only for long-run context features, never as targets.
- Target: mean rent of quarter t+1 for municipality m.
- Information allowed: values up to quarter t. Features are built per row from earlier quarters only.
- Municipalities with an empty rent in the target quarter are not scored (they cannot be checked), and the number excluded is reported.
- Weighting: errors are reported both unweighted and weighted by contracts, because Barcelona and a village of 10 contracts are not the same market.

## Models, in order

1. **Baseline A:** last known quarter's rent.
2. **Baseline B:** same quarter one year earlier, scaled by the Catalonia-wide change since then.
3. **Shrinkage model:** municipality value pulled toward its comarca or province value in proportion to contract count (a small hand-built model, to test whether complexity is needed at all).
4. **Gradient boosting** (scikit-learn): lags, rolling means, contract counts, province-level trend, calendar quarter.
5. **Quantile gradient boosting** or conformal intervals for the uncertainty band.

A more complex model is kept only if it beats the simpler one in the backtest.

## Evaluation

- Rolling-origin backtest, retraining each quarter, over 2023Q3 to 2025Q2.
- A final untouched test: 2025Q3 to 2026Q2, run **once**, after the choice of model is frozen. Never retune on it.
- Metrics: MAE (EUR/month), MAPE, weighted MAPE, interval coverage (target 80%), all also split by municipality size (contracts per quarter) and by province.
- The `renda` of quarter t+1 is only compared against forecasts made with data up to t. Revisions: the publisher may restate past values; the snapshot used is recorded with DVC.

## Stack

| Part | Choice |
|---|---|
| Language | Python 3.12 |
| Data | pandas, Parquet |
| Versioning | DVC pipeline (download, clean, features, train, evaluate). The download stage records the snapshot hash; remote storage is a local or git-ignored folder, no paid service. |
| Models | scikit-learn |
| Tracking | MLflow, local file store (results exported to `docs/evaluation.md`) |
| API | FastAPI, with a container image |
| Report | static page on GitHub Pages |
| Quality | pytest, ruff, GitHub Actions CI |

## Layout

```
src/rentmodel/   ingest, clean, features, baselines, models, backtest, serve
api/             FastAPI app
dvc.yaml         pipeline stages
docs/            PLAN.md, DATA.md, evaluation.md, final_test.md, index.html (report)
tests/
```

## Phases

0. **Data check (done 2026-12-11).** Download, document the schema and gaps in `docs/DATA.md`, confirm the licence, decide on enrichment. Repo, CI, empty package.
1. **Ingestion and cleaning (done 2026-12-11).** Download stage, disjoint quarters, annual history, anonymised rows kept as missing. Tests on parsing and the period logic.
2. **Baselines and backtest harness (done 2026-12-11).** Baselines A and B, the rolling-origin loop, metrics, `docs/evaluation.md`. The final test is not touched.
3. **Models (done 2026-12-11).** Shrinkage, gradient boosting, quantile intervals, all logged in MLflow. Pick one on the backtest only.
4. **DVC pipeline (done 2026-12-11).** `dvc repro` reproduces everything from the raw download; CI runs it on a small fixture.
5. **API (done 2026-12-11).** `POST /predict` (municipality code, quarter) returning estimate, interval, contracts last quarter and a warning flag for small municipalities. Container image, contract test in CI.
6. **Final test and report (final test run once on 2026-12-11).** Run the final test once, write `docs/final_test.md`, publish the report on Pages with the limits stated. Then demo GIF, portfolio card, LinkedIn Projects entry, post.

## Risks

- **Little signal beyond persistence.** Rents move slowly, so the last value is a strong baseline. A result of "boosting does not beat it for large municipalities, helps for small ones" is an acceptable finding and is reported as such.
- **Anonymisation** hides exactly the small municipalities where a model would help most, and the missing values are not random. The report says so.
- **Licence.** If the terms do not allow redistribution, the repo only holds the download script and hashes.
- **Restated data.** The publisher updates the file; results are tied to a recorded snapshot.
