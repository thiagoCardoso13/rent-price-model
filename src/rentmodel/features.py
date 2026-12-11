"""Features for the forecast made at an origin quarter, using only rows up to that quarter."""

import numpy as np
import pandas as pd

PROVINCE_CODE = {"Barcelona": 0, "Girona": 1, "Lleida": 2, "Tarragona": 3}
N_LAGS = 4


def _wide(history: pd.DataFrame, col: str) -> pd.DataFrame:
    return history.pivot(index="code", columns="quarter", values=col).sort_index(axis=1)


def _at(wide: pd.DataFrame, q: pd.Period) -> pd.Series:
    if q in wide.columns:
        return wide[q]
    return pd.Series(np.nan, index=wide.index)


def make_features(history: pd.DataFrame, origin: pd.Period) -> pd.DataFrame:
    """One row per municipality that has a published rent at or before the origin.

    Column `last` is the most recent published rent (the baseline forecast). Everything else is a
    feature. Raises if the history contains anything after the origin.
    """
    if history.quarter.max() > origin:
        raise ValueError("history contains quarters after the origin")
    rent, contracts = _wide(history, "rent"), _wide(history, "contracts")
    last = rent.ffill(axis=1).iloc[:, -1]
    keep = last.dropna().index
    rent, contracts, last = rent.loc[keep], contracts.reindex(keep), last.loc[keep]

    f = pd.DataFrame(index=keep)
    f["last"] = last
    f["log_last"] = np.log(last)
    # Quarters since the last published rent (0 = published at the origin).
    published = rent.notna()
    quarters = list(rent.columns)
    last_pub = published.mul(np.arange(len(quarters)), axis=1).where(published).max(axis=1)
    f["age"] = (quarters.index(origin) if origin in quarters else len(quarters) - 1) - last_pub
    for k in range(1, N_LAGS):
        f[f"lag{k}"] = np.log(_at(rent, origin - k).reindex(keep) / last)
    f["chg4"] = np.log(_at(rent, origin).reindex(keep) / _at(rent, origin - 4).reindex(keep))
    f["contracts0"] = _at(contracts, origin).reindex(keep).fillna(0)
    f["contracts_mean4"] = pd.concat(
        [_at(contracts, origin - k).reindex(keep) for k in range(4)], axis=1
    ).fillna(0).mean(axis=1)
    f["rent_wmean4"] = _weighted_recent_rent(rent, contracts, origin)

    info = history.sort_values("quarter").groupby("code").last()
    info = info.reindex(keep)
    f["province"] = info.province.map(PROVINCE_CODE)
    f["log_population"] = np.log(info.population)
    f["contracts_per_1000"] = 1000 * f.contracts_mean4 / info.population

    # Level of the comarca and market trend, from the latest quarters.
    comarca = info.comarca
    recent = history[history.quarter > origin - 4].dropna(subset=["rent"])
    cm = recent.groupby("comarca").apply(
        lambda g: np.average(g.rent, weights=g.contracts), include_groups=False
    )
    f["log_last_vs_comarca"] = np.log(last / comarca.map(cm))
    now, before = _at(rent, origin), _at(rent, origin - 1)
    both = pd.DataFrame({"now": now, "before": before, "w": _at(contracts, origin - 1)}).dropna()
    both["g"] = np.log(both.now / both.before)
    both["province"] = info.province.reindex(both.index)
    f["market_growth"] = _wavg(both.g, both.w) if len(both) else np.nan
    if both.empty:  # e.g. the origin quarter has no published rent at all
        prov_g = pd.Series(dtype=float)
    else:
        prov_g = both.groupby("province").apply(lambda g: _wavg(g.g, g.w), include_groups=False)
    f["province_growth"] = info.province.map(prov_g).astype(float)
    f["target_quarter"] = (origin + 1).quarter
    return f


def _wavg(values: pd.Series, weights: pd.Series) -> float:
    w = weights.fillna(0)
    return float(np.average(values, weights=w)) if w.sum() > 0 else float("nan")


def _weighted_recent_rent(rent, contracts, origin) -> pd.Series:
    num = pd.Series(0.0, index=rent.index)
    den = pd.Series(0.0, index=rent.index)
    for k in range(4):
        r = _at(rent, origin - k).reindex(rent.index)
        c = _at(contracts, origin - k).reindex(rent.index).fillna(0)
        num += (r * c).fillna(0)
        den += c.where(r.notna(), 0)
    return (num / den).where(den > 0)


FEATURES = [
    "log_last", "age", "lag1", "lag2", "lag3", "chg4", "contracts0", "contracts_mean4",
    "rent_wmean4", "province", "log_population", "contracts_per_1000", "log_last_vs_comarca",
    "market_growth", "province_growth", "target_quarter",
]
