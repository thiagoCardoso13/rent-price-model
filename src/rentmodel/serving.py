"""Live forecast for the quarter after the last one in the panel, with 80% intervals.

Computed once from a panel: the chosen model (see docs/models.md) forecasts every municipality,
and the interval factors come from the model's own errors over the 8 most recent quarters whose
outcome is known. This is serving, not model selection: it uses all data available today.
"""

from dataclasses import dataclass, field

import pandas as pd

from rentmodel.backtest import run_backtest
from rentmodel.features import make_features
from rentmodel.intervals import CALIBRATION_QUARTERS, LEVEL, add_size, interval_factors
from rentmodel.models import shrinkage

MODEL_NAME = "shrinkage_k10_trend"
MODEL = shrinkage(k=10, trend=True)
SMALL = 10  # contracts in the origin quarter under which a municipality counts as small


class NotForecastable(Exception):
    pass


@dataclass
class Forecast:
    code: str
    name: str
    comarca: str
    province: str
    origin_quarter: str
    target_quarter: str
    forecast_eur: float
    interval_low_eur: float
    interval_high_eur: float
    interval_level: float
    contracts_last_quarter: int
    last_published_rent_eur: float
    last_published_quarter: str
    size_bucket: str
    model: str = MODEL_NAME
    warnings: list[str] = field(default_factory=list)


class Predictor:
    def __init__(self, panel: pd.DataFrame):
        self.origin = panel.quarter.max()
        self.target = self.origin + 1
        self.panel = panel
        feats = make_features(panel, self.origin)
        fc = MODEL(panel, self.origin)
        first = self.origin - CALIBRATION_QUARTERS + 1
        targets = list(pd.period_range(first, self.origin, freq="Q"))
        past = run_backtest(panel, {"m": MODEL}, targets=targets, allow_final=True)
        self.factors = interval_factors(past)
        self.table = pd.DataFrame({"forecast": fc}).join(feats[["last", "age"]]).dropna(
            subset=["forecast"]
        )
        info = panel.sort_values("quarter").groupby("code").last()
        self.info = info[["name", "comarca", "province"]]
        at_origin = panel[panel.quarter == self.origin].set_index("code")
        self.contracts = at_origin.contracts
        self.recovered = at_origin.recovered
        self.table["contracts_origin"] = self.contracts.reindex(self.table.index).fillna(0)
        self.table = add_size(self.table)
        if self.factors.empty:
            raise RuntimeError("not enough history to calibrate the intervals")

    def municipalities(self, query: str = "") -> list[dict]:
        q = query.strip().lower()
        df = self.info.reset_index()
        if q:
            df = df[df.name.str.lower().str.contains(q, regex=False) | df.code.str.startswith(q)]
        df = df.assign(forecastable=df.code.isin(self.table.index))
        return df.sort_values("name").to_dict("records")

    def predict(self, code: str) -> Forecast:
        if code not in self.info.index:
            raise KeyError(code)
        if code not in self.table.index:
            raise NotForecastable(
                "this municipality has never had a published rent (fewer than 10 contracts in "
                "every quarter), so there is nothing to forecast from"
            )
        row, info = self.table.loc[code], self.info.loc[code]
        size = str(row["size"])
        lo, hi = self.factors.loc[size]
        age = int(row.age)
        last_q = self.origin - age
        contracts = int(row.contracts_origin)
        warnings = []
        if contracts < SMALL:
            warnings.append(
                f"small municipality: {contracts} new contracts in {self.origin}. Rents are "
                "noisy at this size; in the backtest the typical error was about 11%."
            )
        if age > 0:
            warnings.append(
                f"the last published rent is from {last_q}, {age} quarter(s) before {self.origin}"
            )
        if bool(self.recovered.get(code, False)):
            warnings.append(f"the {self.origin} rent was derived from cumulative figures")
        return Forecast(
            code=code,
            name=info["name"],
            comarca=info.comarca,
            province=info.province,
            origin_quarter=str(self.origin),
            target_quarter=str(self.target),
            forecast_eur=round(float(row.forecast), 2),
            interval_low_eur=round(float(row.forecast * lo), 2),
            interval_high_eur=round(float(row.forecast * hi), 2),
            interval_level=LEVEL,
            contracts_last_quarter=contracts,
            last_published_rent_eur=round(float(row["last"]), 2),
            last_published_quarter=str(last_q),
            size_bucket=size,
            warnings=warnings,
        )
