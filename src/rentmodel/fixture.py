"""Synthetic raw files in the same format as the three sources, for tests and CI.

`python -m rentmodel.fixture data/raw` writes rent.csv, entities.csv and population.json. The
numbers are random (seeded), not real: the fixture only exercises the pipeline end to end.
Every real-data quirk the code handles is present: annual rows before 2019, cumulative periods,
rent hidden under 10 contracts, and a 2026Q1 whose rents are missing although the Jan-Jun row is
complete.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PROVINCE_PREFIX = ["08", "17", "25", "43"]
QUARTER_NAMES = ["gener-març", "abril-juny", "juliol-setembre", "octubre-desembre"]


def make_raw(out_dir: Path, n_towns: int = 60, seed: int = 0) -> None:
    rng = np.random.default_rng(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    rent_rows, entity_rows, pop_series = [], [], []
    for i in range(n_towns):
        code = f"{PROVINCE_PREFIX[i % 4]}{i:03d}"
        name = f"Town {i}"
        size = rng.choice([4, 12, 30, 90, 400], p=[0.3, 0.25, 0.2, 0.15, 0.1])
        base = rng.uniform(350, 1100)
        entity_rows.append((f"{code}{i:05d}", name, f"Comarca {i % 7}", f"P{i % 4}"))
        pop_series.append(
            {
                "MetaData": [
                    {"T3_Variable": "Municipios", "Codigo": code},
                    {"T3_Variable": "Sexo", "Codigo": "0"},
                    {"T3_Variable": "Tamaño de los municipios", "Codigo": "0"},
                ],
                "Data": [
                    {"Anyo": y, "Valor": float(size * 100 + y - 2000)} for y in range(2019, 2027)
                ],
            }
        )
        for y in range(2007, 2019):
            rent_rows.append((code, name, y, "gener-desembre", int(size * 4), base * 0.8, ""))
        level = 0
        quarters = {}
        for y in range(2019, 2027):
            for q in range(4):
                if (y, q) > (2026, 1):
                    break
                level += 1
                contracts = int(max(1, rng.poisson(size)))
                rent = base * 1.008**level * np.exp(rng.normal(0, 0.15 / np.sqrt(contracts + 1)))
                quarters[(y, q)] = (contracts, round(rent, 2))
        for (y, q), (c, r) in quarters.items():
            hidden = c < 10 or (y, q) == (2026, 0)
            rent_rows.append((code, name, y, QUARTER_NAMES[q], c, None if hidden else r, ""))
        for y in range(2019, 2027):
            for last_q, label in ((1, "gener-juny"), (2, "gener-setembre"), (3, "gener-desembre")):
                part = [quarters[(y, k)] for k in range(last_q + 1) if (y, k) in quarters]
                if len(part) != last_q + 1:
                    continue
                c = sum(p[0] for p in part)
                r = sum(p[0] * p[1] for p in part) / c
                rent_rows.append((code, name, y, label, c, None if c < 10 else round(r, 2), ""))
    cols = [
        "codi_territorial", "nom_territori", "any", "periode", "habitatges", "renda", "tram_preus",
    ]
    rent = pd.DataFrame(rent_rows, columns=cols)
    rent.insert(0, "ambit_territorial", "Municipi")
    rent.to_csv(out_dir / "rent.csv", index=False)
    pd.DataFrame(entity_rows, columns=["codi_municipi", "municipi", "comarca", "provincia"]).to_csv(
        out_dir / "entities.csv", index=False
    )
    (out_dir / "population.json").write_text(json.dumps(pop_series))


if __name__ == "__main__":
    make_raw(Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw"))
