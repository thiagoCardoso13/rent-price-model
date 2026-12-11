"""Turn the raw files into a quarterly municipality panel.

Rules, all tested in tests/test_clean.py:
- Only the four disjoint quarters are observations. Cumulative periods are used for one thing:
  filling the rent the publisher left out of a quarter that has 10 or more contracts
  (see `recover_rents`). Rents below 10 contracts are never recovered: the publisher hides them
  on purpose and its licence forbids reversing that.
- An empty rent stays NaN. It is never filled with zero or a mean.
"""

import json
from pathlib import Path

import pandas as pd

from rentmodel.sources import ANNUAL, QUARTERS, ine_code

MIN_CONTRACTS = 10  # the publisher shows a rent from this many contracts
PROVINCES = {"08": "Barcelona", "17": "Girona", "25": "Lleida", "43": "Tarragona"}
CUMULATIVE = {"gener-març": 1, "gener-juny": 2, "gener-setembre": 3, "gener-desembre": 4}


def load_rent(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"codi_territorial": str})
    df = df.rename(
        columns={
            "codi_territorial": "code",
            "nom_territori": "name",
            "any": "year",
            "periode": "period",
            "habitatges": "contracts",
            "renda": "rent",
        }
    )
    df["year"] = df["year"].astype(int)
    df["contracts"] = df["contracts"].astype(int)
    return df[["code", "name", "year", "period", "contracts", "rent"]]


def recover_rents(rent: pd.DataFrame) -> pd.DataFrame:
    """Fill a quarter's missing rent from cumulative periods, when it is safe.

    A cumulative rent is the contract-weighted mean of its quarters, so
    rent_k = (C_k * R_k - C_{k-1} * R_{k-1}) / (C_k - C_{k-1}) for the quarter k, and for Q1
    rent_1 = (C_2 * R_2 - c_2 * r_2) / c_1 from the Jan-Jun row and the Apr-Jun quarter.
    Used only when the quarter has MIN_CONTRACTS or more contracts and the contract counts add up
    exactly. Adds `recovered` (bool); published values are never changed.
    """
    rent = rent.copy()
    rent["recovered"] = False
    key = rent.set_index(["code", "year", "period"])
    for idx in rent.index[rent.period.isin(QUARTERS) & rent.rent.isna()]:
        row = rent.loc[idx]
        if row.contracts < MIN_CONTRACTS:
            continue
        q = QUARTERS[row.period]
        value = _derive(key, row.code, row.year, q, row.contracts)
        if value is not None:
            rent.loc[idx, "rent"] = value
            rent.loc[idx, "recovered"] = True
    return rent


def _get(key: pd.DataFrame, code: str, year: int, period: str):
    try:
        r = key.loc[(code, year, period)]
    except KeyError:
        return None
    return r if r.rent == r.rent else None  # NaN check


def _derive(key: pd.DataFrame, code: str, year: int, q: int, contracts: int) -> float | None:
    names = {v: k for k, v in QUARTERS.items()}
    cum = {v: k for k, v in CUMULATIVE.items()}
    if q == 1:
        h1, q2 = _get(key, code, year, cum[2]), _get(key, code, year, names[2])
        if h1 is None or q2 is None or q2.contracts + contracts != h1.contracts:
            return None
        return (h1.contracts * h1.rent - q2.contracts * q2.rent) / contracts
    now, before = _get(key, code, year, cum[q]), _get(key, code, year, cum[q - 1])
    if now is None or before is None or before.contracts + contracts != now.contracts:
        return None
    return (now.contracts * now.rent - before.contracts * before.rent) / contracts


def quarterly(rent: pd.DataFrame) -> pd.DataFrame:
    """Disjoint quarters, one row per municipality and quarter, with a `quarter` Period."""
    q = rent[rent.period.isin(QUARTERS)].copy()
    labels = q.year.astype(str) + "Q" + q.period.map(QUARTERS).astype(str)
    q["quarter"] = pd.PeriodIndex(labels, freq="Q")
    if q.duplicated(["code", "quarter"]).any():
        raise ValueError("duplicate municipality-quarter rows in the source")
    cols = ["code", "name", "quarter", "contracts", "rent", "recovered"]
    return q[cols].sort_values(["code", "quarter"]).reset_index(drop=True)


def annual(rent: pd.DataFrame) -> pd.DataFrame:
    """Yearly rows (2007 on) for long-run context. Never a forecast target."""
    a = rent[rent.period == ANNUAL][["code", "year", "contracts", "rent"]]
    return a.sort_values(["code", "year"]).reset_index(drop=True)


def load_entities(path: Path) -> pd.DataFrame:
    e = pd.read_csv(path, dtype=str)
    e["code"] = e.codi_municipi.map(ine_code)
    e = e[["code", "comarca"]].dropna().drop_duplicates("code")
    e["province"] = e.code.str[:2].map(PROVINCES)  # some source rows lack the province name
    return e


def load_population(path: Path, codes: set[str]) -> pd.DataFrame:
    """Total inhabitants per municipality and year from the INE Tempus response."""
    rows = []
    for series in json.loads(path.read_text()):
        meta = {m["T3_Variable"]: m for m in series.get("MetaData", [])}
        mun = meta.get("Municipios")
        if not mun or mun["Codigo"] not in codes:
            continue
        if meta.get("Sexo", {}).get("Codigo") != "0":
            continue
        if meta.get("Tamaño de los municipios", {}).get("Codigo") != "0":
            continue
        for d in series["Data"]:
            if d["Valor"] is not None:
                rows.append((mun["Codigo"], int(d["Anyo"]), float(d["Valor"])))
    pop = pd.DataFrame(rows, columns=["code", "year", "population"])
    return pop.drop_duplicates(["code", "year"]).reset_index(drop=True)


def build_panel(raw_dir: Path = Path("data/raw")) -> tuple[pd.DataFrame, pd.DataFrame]:
    rent = recover_rents(load_rent(raw_dir / "rent.csv"))
    panel = quarterly(rent)
    panel = panel.merge(load_entities(raw_dir / "entities.csv"), on="code", how="left")
    pop = load_population(raw_dir / "population.json", set(panel.code))
    panel["year"] = panel.quarter.dt.year
    panel = panel.merge(pop, on=["code", "year"], how="left").drop(columns="year")
    return panel, annual(rent)


if __name__ == "__main__":
    out = Path("data/processed")
    out.mkdir(parents=True, exist_ok=True)
    panel, hist = build_panel()
    panel.to_parquet(out / "panel.parquet")
    hist.to_parquet(out / "annual.parquet")
    print(f"panel {len(panel)} rows, {panel.recovered.sum()} recovered; annual {len(hist)} rows")
