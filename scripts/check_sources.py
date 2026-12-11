"""Download the three sources and print the facts quoted in docs/DATA.md."""

import io
import json

import pandas as pd
import requests

from rentmodel.sources import ENTITIES_URL, POPULATION_URL, RENT_URL, ine_code, quarter_of


def get(url: str) -> requests.Response:
    r = requests.get(url, timeout=180)
    r.raise_for_status()
    return r


def main() -> None:
    rent = pd.read_csv(io.StringIO(get(RENT_URL).text), dtype={"codi_territorial": str})
    print(f"rent: {len(rent)} rows, {rent.codi_territorial.nunique()} municipalities, "
          f"years {rent['any'].min()}-{rent['any'].max()}")
    print(f"rent: {rent.renda.isna().sum()} rows with empty rent "
          f"({rent.renda.isna().mean():.0%})")
    q = rent[rent.periode.map(quarter_of).notna()]
    print(f"rent: {len(q)} rows in disjoint quarters, first year {q['any'].min()}")

    ents = pd.read_csv(io.StringIO(get(ENTITIES_URL).text), dtype=str)
    ents["ine"] = ents.codi_municipi.map(ine_code)
    codes = set(rent.codi_territorial)
    print(f"entities: {len(codes & set(ents.ine))} of {len(codes)} municipalities mapped")

    pop = json.loads(get(POPULATION_URL).text)
    found = {
        m["Codigo"]
        for s in pop
        for m in s.get("MetaData", [])
        if m["T3_Variable"] == "Municipios" and m["Codigo"] in codes
    }
    print(f"population: {len(found)} of {len(codes)} municipalities found")


if __name__ == "__main__":
    main()
