"""The final test: run once, with the model frozen, on 2025Q3 to 2026Q2.

The model is `shrinkage_k10_trend`, chosen on the backtest (docs/models.md) before this script
existed. Baselines are reported next to it. Nothing here feeds back into the choice, and the script
refuses to overwrite docs/final_test.md, so a second run cannot quietly replace the first.
"""

import subprocess
from datetime import date
from pathlib import Path

import pandas as pd

from rentmodel.backtest import FINAL_TARGETS, common_rows, coverage, run_backtest
from rentmodel.baselines import MODELS
from rentmodel.evaluate import md
from rentmodel.intervals import CALIBRATION_QUARTERS, LEVEL, backtest_intervals, coverage_table
from rentmodel.models import shrinkage

OUT = Path("docs/final_test.md")
CHOSEN = "shrinkage_k10_trend"
FROZEN = {**MODELS, CHOSEN: shrinkage(k=10, trend=True)}


def summarize_all(res: pd.DataFrame, by: str | None = None) -> pd.DataFrame:
    from rentmodel.backtest import SIZE_BINS, SIZE_LABELS, metrics

    df = common_rows(res).copy()
    df["size"] = pd.cut(df.contracts_origin, SIZE_BINS, labels=SIZE_LABELS)
    df["target"] = df.target.astype(str)
    keys = ["model"] + ([by] if by else [])
    return df.groupby(keys, observed=True).apply(metrics, include_groups=False)


def main(force: bool = False) -> None:
    if OUT.exists() and not force:
        raise SystemExit(f"{OUT} exists: the final test was already run and is not repeated")
    panel = pd.read_parquet("data/processed/panel.parquet")
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True
    ).stdout.strip()

    res = run_backtest(panel, FROZEN, targets=FINAL_TARGETS, allow_final=True)
    masked = panel.copy()
    masked.loc[masked.recovered, "rent"] = float("nan")
    res_masked = run_backtest(masked, FROZEN, targets=FINAL_TARGETS, allow_final=True)
    ivals = backtest_intervals(panel, FROZEN[CHOSEN], FINAL_TARGETS, allow_final=True)

    overall = summarize_all(res)
    last = common_rows(res)
    wins = 0
    per = last.assign(ape=(last.forecast - last.actual).abs() / last.actual)
    per = per.groupby(["target", "model"]).ape.mean().unstack()
    wins = int((per[CHOSEN] < per["last_value"]).sum())

    text = f"""# Final test

Run once on {date.today()} (code at commit `{commit}`), on the held-out quarters
{FINAL_TARGETS[0]} to {FINAL_TARGETS[-1]}, which were not used to choose or tune anything. The
model, `{CHOSEN}`, was fixed beforehand in [models.md](models.md); the baselines are the same as
in the backtest. The script refuses to overwrite this file.

Rows compared are municipality-quarters where every model produced a forecast and a rent was
published. The rents of 2026Q1 were missing at the source for 222 municipalities and were derived
from cumulative rows ([DATA.md](DATA.md)); the second table repeats the test **without** any
derived rent, as target or as input.

## Overall

{md(overall)}

`{CHOSEN}` has a lower MAPE than last value in {wins} of {per.shape[0]} quarters.

## Without the derived 2026Q1 rents

{md(summarize_all(res_masked))}

## By size of the municipality (contracts in the origin quarter)

{md(summarize_all(res, "size"))}

## By target quarter

{md(summarize_all(res, "target"))}

## Coverage of the forecasts

{md(coverage(res, panel))}

## 80% intervals

Walk-forward conformal intervals for `{CHOSEN}`, calibrated each quarter on its own errors over the
previous {CALIBRATION_QUARTERS} quarters. Target coverage {LEVEL:.0%}.

{md(coverage_table(ivals).rename_axis("size bucket"))}
"""
    OUT.write_text(text)
    print(text)


if __name__ == "__main__":
    import sys

    main(force="--force" in sys.argv)
