"""Run the backtest for the baselines and write docs/evaluation.md. Never touches the final test."""

from pathlib import Path

import pandas as pd

from rentmodel.backtest import (
    BACKTEST_TARGETS,
    coverage,
    run_backtest,
    summarize,
)
from rentmodel.baselines import MODELS


def md(df: pd.DataFrame, floatfmt: str = ".2f") -> str:
    df = df.reset_index()
    head = "| " + " | ".join(map(str, df.columns)) + " |"
    sep = "|" + "---|" * len(df.columns)
    rows = []
    for _, r in df.iterrows():
        cells = [
            f"{v:,.0f}" if c == "n" else (f"{v:{floatfmt}}" if isinstance(v, float) else str(v))
            for c, v in r.items()
        ]
        rows.append("| " + " | ".join(cells) + " |")
    return "\n".join([head, sep, *rows])


def main(panel_path: Path = Path("data/processed/panel.parquet")) -> None:
    panel = pd.read_parquet(panel_path)
    res = run_backtest(panel, MODELS)
    res.to_parquet(Path("data/processed/backtest_baselines.parquet"))
    first, last = BACKTEST_TARGETS[0], BACKTEST_TARGETS[-1]

    text = f"""# Evaluation

Rolling-origin backtest of the baselines, targets {first} to {last} ({len(BACKTEST_TARGETS)}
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

{md(summarize(res))}

## By size of the municipality

Size is the number of contracts in the origin quarter (known at forecast time).

{md(summarize(res, "size"))}

## By province

{md(summarize(res, "province"))}

## By target quarter

{md(summarize(res, "target"))}

## Coverage

How many municipality-quarters in the backtest window have a published rent, and how many each
model scored. A model that does not forecast a municipality (no earlier rent, or no rent a year
earlier) is not penalised in the tables above, which use the common rows; this table shows what
it leaves out.

{md(coverage(res, panel))}

## Caveats

- A rent exists only when the municipality has 10 or more contracts, so only those are scored.
  Small municipalities are not evaluated at all, and nothing here says how a model does on them.
- The 2026Q1 rents recovered from cumulative rows are all in the final test period, not here.
"""
    Path("docs/evaluation.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
