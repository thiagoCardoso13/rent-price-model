"""Rolling-origin backtest.

For each target quarter T, the forecaster sees only rows with quarter <= T-1 and forecasts T.
It is then scored against the rent published for T. Municipalities with no rent in T are not
scored (the number is reported).

The final test period is off limits here: asking for it raises, unless allow_final=True, which
only `final_test` code should do, once, after the model is frozen.
"""

from collections.abc import Callable

import numpy as np
import pandas as pd

BACKTEST_TARGETS = list(pd.period_range("2023Q3", "2025Q2", freq="Q"))
FINAL_TARGETS = list(pd.period_range("2025Q3", "2026Q2", freq="Q"))

Forecaster = Callable[[pd.DataFrame, pd.Period], pd.Series]

SIZE_BINS = [0, 9, 29, 99, np.inf]
SIZE_LABELS = ["<10", "10-29", "30-99", "100+"]


class FinalTestGuard(RuntimeError):
    pass


def run_backtest(
    panel: pd.DataFrame,
    models: dict[str, Forecaster],
    targets: list[pd.Period] = BACKTEST_TARGETS,
    allow_final: bool = False,
) -> pd.DataFrame:
    """One row per municipality, target quarter and model: forecast and actual.

    Columns: model, target, code, forecast, actual, contracts_origin (contracts in the origin
    quarter, known at forecast time), contracts_target, province.
    """
    if not allow_final and any(t in FINAL_TARGETS for t in targets):
        raise FinalTestGuard("the final test period must not be used for model selection")
    out = []
    for target in targets:
        origin = target - 1
        history = panel[panel.quarter <= origin]
        assert history.quarter.max() <= origin  # nothing from the target or later
        truth = panel[panel.quarter == target].set_index("code")
        known = history[history.quarter == origin].set_index("code").contracts
        for name, fn in models.items():
            fc = fn(history, origin)
            df = pd.DataFrame({"forecast": fc})
            df["actual"] = truth.rent.reindex(df.index)
            df["contracts_target"] = truth.contracts.reindex(df.index)
            df["contracts_origin"] = known.reindex(df.index)
            df["province"] = truth.province.reindex(df.index)
            df["model"], df["target"] = name, target
            out.append(df.rename_axis("code").reset_index())
    return pd.concat(out, ignore_index=True)


def scored(results: pd.DataFrame) -> pd.DataFrame:
    """Rows that have both a forecast and a published actual."""
    return results.dropna(subset=["forecast", "actual"])


def common_rows(results: pd.DataFrame) -> pd.DataFrame:
    """Keep only municipality-quarters scored by every model, so models are compared like for
    like."""
    s = scored(results)
    n_models = results.model.nunique()
    counts = s.groupby(["code", "target"]).model.transform("nunique")
    return s[counts == n_models]


def metrics(df: pd.DataFrame) -> pd.Series:
    err = df.forecast - df.actual
    ape = err.abs() / df.actual
    w = df.contracts_target
    return pd.Series(
        {
            "n": len(df),
            "mae_eur": err.abs().mean(),
            "mape_pct": 100 * ape.mean(),
            "weighted_mape_pct": 100 * (ape * w).sum() / w.sum(),
            "bias_pct": 100 * (err / df.actual).mean(),
        }
    )


def summarize(results: pd.DataFrame, by: str | None = None) -> pd.DataFrame:
    """Metrics per model on the common rows, optionally split by a column or `size`/`target`."""
    df = common_rows(results).copy()
    df["size"] = pd.cut(df.contracts_origin, SIZE_BINS, labels=SIZE_LABELS)
    df["target"] = df.target.astype(str)
    keys = ["model"] + ([by] if by else [])
    return df.groupby(keys, observed=True).apply(metrics, include_groups=False)


def coverage(results: pd.DataFrame, panel: pd.DataFrame) -> pd.DataFrame:
    """How many municipality-targets have a published rent, and how many each model forecasts."""
    targets = sorted(results.target.unique())
    actual = panel[panel.quarter.isin(targets) & panel.rent.notna()]
    rows = []
    for name, g in results.groupby("model"):
        s = scored(g)
        rows.append(
            {
                "model": name,
                "targets_with_actual": len(actual),
                "scored": len(s),
                "share_scored_pct": 100 * len(s) / len(actual),
            }
        )
    return pd.DataFrame(rows).set_index("model")
