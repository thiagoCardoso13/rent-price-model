"""Backtest every model variant, log each to MLflow, and write docs/models.md.

Selection rule: among variants whose contract-weighted MAPE is no worse than the last-value
baseline's, the lowest MAPE on the rows scored by every variant; a more complex variant must beat
a simpler one by more than 0.05 points to be preferred. The final test period is never used here.

The weighted-MAPE condition started as a check after the choice. The first run chose a variant that
failed it, so it became a filter. That was decided after seeing the results, and the notes say so.
"""

from pathlib import Path

import pandas as pd

from rentmodel import models
from rentmodel.backtest import BACKTEST_TARGETS, common_rows, metrics, run_backtest
from rentmodel.baselines import MODELS as BASELINES
from rentmodel.evaluate import md
from rentmodel.features import FEATURES
from rentmodel.intervals import LEVEL, backtest_intervals, coverage_table

NO_POPULATION = [c for c in FEATURES if c not in ("log_population", "contracts_per_1000")]

# name -> (complexity rank, params, forecaster)
VARIANTS = {
    "last_value": (0, {}, BASELINES["last_value"]),
    "last_year_scaled": (0, {}, BASELINES["last_year_scaled"]),
}
for k in (0, 10, 20, 40, 80):
    for trend in (True, False):
        VARIANTS[f"shrinkage_k{k}_{'trend' if trend else 'flat'}"] = (
            1, {"k": k, "trend": trend}, models.shrinkage(k=k, trend=trend),
        )
for depth in (2, 3, 4):
    for iters in (100, 200, 400):
        p = {"max_depth": depth, "max_iter": iters}
        VARIANTS[f"gb_d{depth}_i{iters}"] = (2, p, models.gradient_boosting(**p))
for name, p in {
    "gb_squared": {"loss": "squared_error"},
    "gb_sqrt_weight": {"weight": "sqrt_contracts"},
    "gb_no_population": {"features": NO_POPULATION},
}.items():
    VARIANTS[name] = (2, p, models.gradient_boosting(**p))


def choose(table: pd.DataFrame, rank: dict[str, int], margin: float = 0.05) -> str:
    """Best MAPE among variants not worse than last_value on weighted MAPE; among those within
    `margin` of the best, the least complex, then the best MAPE."""
    table = table[table.weighted_mape_pct <= table.loc["last_value", "weighted_mape_pct"]]
    best = table.mape_pct.min()
    close = table[table.mape_pct <= best + margin]
    r = close.index.map(rank)
    return close.assign(rank=r).sort_values(["rank", "mape_pct"]).index[0]


def _quarters_won(common: pd.DataFrame, chosen: str) -> tuple[int, int]:
    q = common[common.model.isin([chosen, "last_value"])]
    mape = q.assign(ape=(q.forecast - q.actual).abs() / q.actual)
    per = mape.groupby(["target", "model"]).ape.mean().unstack()
    return int((per[chosen] < per["last_value"]).sum()), len(per)


def main() -> None:
    import mlflow  # only needed to train; kept out of the test and CI install

    panel = pd.read_parquet("data/processed/panel.parquet")
    forecasters = {n: v[2] for n, v in VARIANTS.items()}
    res = run_backtest(panel, forecasters)
    res.to_parquet("data/processed/backtest_variants.parquet")
    common = common_rows(res)
    table = common.groupby("model").apply(metrics, include_groups=False)
    rank = {n: v[0] for n, v in VARIANTS.items()}
    chosen = choose(table, rank)

    mlflow.set_tracking_uri("sqlite:///mlflow.db")
    mlflow.set_experiment("rent-backtest")
    for name, (_, params, _) in VARIANTS.items():
        with mlflow.start_run(run_name=name):
            mlflow.log_params({"variant": name, **{k: str(v) for k, v in params.items()}})
            mlflow.log_metrics({k: float(v) for k, v in table.loc[name].items()})
            mlflow.set_tag("chosen", str(name == chosen))

    ordered = table.sort_values("mape_pct")
    wins = _quarters_won(common, chosen)
    by_size = (
        common[common.model.isin(["last_value", chosen])]
        .assign(size=lambda d: pd.cut(d.contracts_origin, [0, 9, 29, 99, float("inf")],
                                      labels=["<10", "10-29", "30-99", "100+"]))
        .groupby(["model", "size"], observed=True)
        .apply(metrics, include_groups=False)
    )
    text = f"""# Model notes

Every variant below was backtested over {BACKTEST_TARGETS[0]} to {BACKTEST_TARGETS[-1]} and
logged to MLflow (experiment `rent-backtest`, local `mlflow.db`). Regenerate with
`python -m rentmodel.train`. The final test period has not been used.

Rows compared: the {int(table.n.iloc[0]):,} municipality-quarters scored by **every** variant.

**Selection rule**: among variants whose weighted MAPE is no worse than the last-value baseline's,
the lowest MAPE; a more complex variant must beat a simpler one by more than 0.05 points to be
preferred. The first version of the rule only *checked* the weighted MAPE after picking the
lowest MAPE. That run picked `shrinkage_k10_flat` (MAPE 7.36%), whose weighted MAPE (4.74%) is
worse than last value's (4.56%), so the check became a filter. I made that change after seeing the
results. Many variants were tried on the same backtest, so the winner's numbers are somewhat
optimistic, and the differences among the top variants (about 0.1 points) are within noise; the
held-out final test is what measures the choice.

**Chosen: `{chosen}`.**

## All variants, best first

{md(ordered)}

## Chosen model against last value, by size

Size is the number of contracts in the origin quarter.

{md(by_size)}

## Consistency

In {wins[0]} of {wins[1]} backtest quarters `{chosen}` has a lower MAPE than last value.

## Models

- **shrinkage**: no fitting. The municipality's contract-weighted rent over 4 quarters, pulled
  toward its comarca's level with `k` pseudo-contracts, optionally times the Catalonia-wide change
  of the last quarter.
- **gb**: scikit-learn `HistGradientBoostingRegressor`, refitted at every origin on all earlier
  forecasts whose outcome was already known. It predicts the log change from the last published
  rent to the next quarter's rent, so it can only correct the baseline, not replace it. Features
  are in `src/rentmodel/features.py` (lags, age of the last rent, contracts, comarca level,
  province and market growth, population, quarter).
"""
    ivals = backtest_intervals(panel, VARIANTS[chosen][2], BACKTEST_TARGETS[2:])
    cov = coverage_table(ivals).rename_axis("size bucket")
    worst = cov.iloc[1:].coverage_pct.idxmin()
    cov_note = (
        f"Overall coverage is {cov.loc['all', 'coverage_pct']:.0f}% against the {LEVEL:.0%} "
        f"target; the lowest is {cov.loc[worst, 'coverage_pct']:.0f}% in the {worst} bucket. "
        "The widths are not tuned further."
    )
    text += f"""
## Prediction intervals

80% intervals for `{chosen}`, by split conformal calibration: the interval for a target quarter
uses only the log errors of the same model over the previous 8 target quarters, in the same size
bucket. Scored on {BACKTEST_TARGETS[2]} to {BACKTEST_TARGETS[-1]}, the quarters that have a full
calibration window ahead of them. Coverage should be near 80%.

{md(cov)}

{cov_note}
"""
    Path("docs/models.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
