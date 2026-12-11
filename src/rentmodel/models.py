"""Learned and shrinkage forecasters, same interface as the baselines:
(history up to the origin, origin) -> forecast Series for the next quarter.
"""

import numpy as np
import pandas as pd

from rentmodel.features import FEATURES, make_features

MIN_TRAIN_ORIGINS = 4  # a model is fitted only when this many earlier forecasts can be scored


def training_set(history: pd.DataFrame, origin: pd.Period) -> pd.DataFrame:
    """Examples for forecasting `origin + 1`: every earlier origin o with o + 1 <= origin, whose
    target (the rent of o + 1) was already published at the origin."""
    first = history.quarter.min() + 4  # lags need a year of history
    rent = history.pivot(index="code", columns="quarter", values="rent")
    parts = []
    for o in pd.period_range(first, origin - 1, freq="Q"):
        f = make_features(history[history.quarter <= o], o)
        f["y"] = np.log(rent[o + 1].reindex(f.index) / f["last"])
        f["target"] = o + 1
        parts.append(f.dropna(subset=["y"]))
    return pd.concat(parts) if parts else pd.DataFrame()


def gradient_boosting(
    max_iter: int = 200,
    learning_rate: float = 0.05,
    max_depth: int = 3,
    min_samples_leaf: int = 20,
    loss: str = "absolute_error",
    weight: str = "none",
    features: list[str] | None = None,
):
    """Predicts the log change from the last published rent to the next quarter's rent."""
    cols = features or FEATURES

    def forecast(history: pd.DataFrame, origin: pd.Period) -> pd.Series:
        train = training_set(history, origin)
        if train.empty or train.target.nunique() < MIN_TRAIN_ORIGINS:
            return pd.Series(dtype=float)
        from sklearn.ensemble import HistGradientBoostingRegressor  # not needed to serve

        w = None
        if weight == "sqrt_contracts":
            w = np.sqrt(train.contracts_mean4.clip(lower=1))
        model = HistGradientBoostingRegressor(
            max_iter=max_iter, learning_rate=learning_rate, max_depth=max_depth,
            min_samples_leaf=min_samples_leaf, loss=loss, random_state=0,
        )
        model.fit(train[cols], train.y, sample_weight=w)
        now = make_features(history, origin)
        return now["last"] * np.exp(model.predict(now[cols]))

    return forecast


def shrinkage(k: float = 20.0, trend: bool = True):
    """Hand-built model with no fitting.

    Level: the municipality's contract-weighted rent over the last 4 quarters, pulled toward its
    comarca's level with `k` pseudo-contracts (few contracts, so a noisy mean, so more pull).
    Trend: times the Catalonia-wide change of the last quarter, if `trend`.
    """

    def forecast(history: pd.DataFrame, origin: pd.Period) -> pd.Series:
        f = make_features(history, origin)
        own = f.rent_wmean4.fillna(f["last"])
        n = f.contracts_mean4 * 4
        comarca_level = np.exp(f.log_last - f.log_last_vs_comarca)
        level = (n * own + k * comarca_level) / (n + k)
        if trend:
            level = level * np.exp(f.market_growth.fillna(0))
        return level

    return forecast
