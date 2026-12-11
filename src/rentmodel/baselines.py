"""Forecasters. Each takes the history up to the origin quarter and returns a forecast for the
next quarter, as a Series indexed by municipality code.

Only municipalities the method can say something about appear in the result.
"""

import pandas as pd


def _wide(history: pd.DataFrame) -> pd.DataFrame:
    """Rent per municipality (rows) and quarter (columns), sorted by quarter."""
    return history.pivot(index="code", columns="quarter", values="rent").sort_index(axis=1)


def last_value(history: pd.DataFrame, origin: pd.Period) -> pd.Series:
    """Baseline A: the most recent published rent of each municipality, however old."""
    wide = _wide(history)
    return wide.ffill(axis=1).iloc[:, -1].dropna()


def last_year_scaled(history: pd.DataFrame, origin: pd.Period) -> pd.Series:
    """Baseline B: the rent of the same quarter a year before the target, scaled by how much the
    Catalonia-wide level moved between the quarter a year before the origin and the origin.

    The level change is the contract-weighted mean rent ratio over the municipalities that have a
    rent in both quarters (weights: contracts a year before the origin).
    """
    wide = _wide(history)
    base_q, now_q = origin - 4, origin
    if base_q not in wide.columns or now_q not in wide.columns:
        return pd.Series(dtype=float)
    both = wide[[base_q, now_q]].dropna()
    if both.empty:
        return pd.Series(dtype=float)
    w = history[history.quarter == base_q].set_index("code").contracts.reindex(both.index)
    ratio = (both[now_q] * w).sum() / (both[base_q] * w).sum()
    same_quarter_last_year = origin + 1 - 4
    if same_quarter_last_year not in wide.columns:
        return pd.Series(dtype=float)
    return (wide[same_quarter_last_year] * ratio).dropna()


MODELS = {
    "last_value": last_value,
    "last_year_scaled": last_year_scaled,
}
