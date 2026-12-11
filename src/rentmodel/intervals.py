"""Prediction intervals by split conformal calibration, walk-forward.

For target quarter T, the calibration set is the log errors log(actual / forecast) of the same
model on the previous CALIBRATION_QUARTERS targets (T-8 .. T-1), whose outcomes were already known
when T was forecast. The interval is forecast * exp(lower, upper empirical quantiles), computed per
size bucket (contracts in the origin quarter), because small municipalities are far noisier.
"""

import numpy as np
import pandas as pd

from rentmodel.backtest import SIZE_BINS, SIZE_LABELS, Forecaster, run_backtest

CALIBRATION_QUARTERS = 8
MIN_CALIBRATION = 30
LEVEL = 0.80


def add_size(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["size"] = pd.cut(df.contracts_origin.fillna(0), SIZE_BINS, labels=SIZE_LABELS)
    return df


def interval_factors(calibration: pd.DataFrame, level: float = LEVEL) -> pd.DataFrame:
    """Lower and upper multiplicative factors per size bucket from past errors."""
    cal = add_size(calibration.dropna(subset=["forecast", "actual"]))
    cal["log_err"] = np.log(cal.actual / cal.forecast)
    lo_q, hi_q = (1 - level) / 2, 1 - (1 - level) / 2
    rows = {}
    for size, g in cal.groupby("size", observed=True):
        if len(g) >= MIN_CALIBRATION:
            rows[size] = (np.exp(g.log_err.quantile(lo_q)), np.exp(g.log_err.quantile(hi_q)))
    out = pd.DataFrame(rows, index=["lo", "hi"]).T
    if out.empty:  # too little history to say anything
        return out
    # A bucket with too few errors borrows the widest factors seen, never the narrowest.
    for size in SIZE_LABELS:
        if size not in out.index:
            out.loc[size] = (out.lo.min(), out.hi.max())
    return out


def backtest_intervals(
    panel: pd.DataFrame,
    model: Forecaster,
    targets: list[pd.Period],
    level: float = LEVEL,
    allow_final: bool = False,
) -> pd.DataFrame:
    """Forecasts with lo/hi for each target, calibrated only on earlier targets."""
    earliest = targets[0] - CALIBRATION_QUARTERS
    all_targets = list(pd.period_range(earliest, targets[-1], freq="Q"))
    res = run_backtest(panel, {"m": model}, targets=all_targets, allow_final=allow_final)
    out = []
    for t in targets:
        cal = res[(res.target >= t - CALIBRATION_QUARTERS) & (res.target < t)]
        fac = interval_factors(cal, level)
        now = add_size(res[res.target == t])
        if fac.empty:
            continue
        now["lo"] = now.forecast * now["size"].astype(str).map(fac.lo).astype(float)
        now["hi"] = now.forecast * now["size"].astype(str).map(fac.hi).astype(float)
        out.append(now)
    return pd.concat(out, ignore_index=True)


def coverage_table(df: pd.DataFrame) -> pd.DataFrame:
    d = df.dropna(subset=["actual", "lo", "hi"]).copy()
    d["inside"] = (d.actual >= d.lo) & (d.actual <= d.hi)
    d["width_pct"] = 100 * (d.hi - d.lo) / d.forecast
    overall = pd.DataFrame(
        {"n": [len(d)], "coverage_pct": [100 * d.inside.mean()],
         "mean_width_pct": [d.width_pct.mean()]},
        index=["all"],
    )
    by = d.groupby("size", observed=True).agg(
        n=("inside", "size"), coverage_pct=("inside", "mean"), mean_width_pct=("width_pct", "mean")
    )
    by["coverage_pct"] *= 100
    return pd.concat([overall, by])
