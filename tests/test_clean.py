import json

import numpy as np
import pandas as pd
import pytest

from rentmodel.clean import (
    annual,
    load_entities,
    load_population,
    quarterly,
    recover_rents,
)


def rows(*items):
    return pd.DataFrame(
        items, columns=["code", "name", "year", "period", "contracts", "rent"]
    )


def test_only_disjoint_quarters_and_annual_split():
    r = rows(
        ("08001", "A", 2024, "gener-març", 20, 700.0),
        ("08001", "A", 2024, "gener-juny", 50, 710.0),
        ("08001", "A", 2024, "gener-desembre", 200, 720.0),
        ("08001", "A", 2018, "gener-desembre", 90, 600.0),
    )
    q = quarterly(recover_rents(r))
    assert list(q.quarter.astype(str)) == ["2024Q1"]
    assert list(annual(r).year) == [2018, 2024]


def test_duplicate_quarter_is_an_error():
    r = rows(
        ("08001", "A", 2024, "gener-març", 20, 700.0),
        ("08001", "A", 2024, "gener-març", 20, 701.0),
    )
    with pytest.raises(ValueError):
        quarterly(recover_rents(r))


def test_missing_rent_stays_missing():
    r = rows(("08001", "A", 2024, "gener-març", 4, np.nan))
    q = quarterly(recover_rents(r))
    assert q.rent.isna().all() and not q.recovered.any()


def test_recovers_q1_from_half_year_and_q2():
    # Q1: 20 contracts at 600, Q2: 30 at 800, so Jan-Jun: 50 contracts at 720.
    r = rows(
        ("08001", "A", 2026, "gener-març", 20, np.nan),
        ("08001", "A", 2026, "abril-juny", 30, 800.0),
        ("08001", "A", 2026, "gener-juny", 50, 720.0),
    )
    q = quarterly(recover_rents(r)).set_index("quarter")
    assert q.loc["2026Q1", "rent"] == pytest.approx(600.0)
    assert bool(q.loc["2026Q1", "recovered"])
    assert q.loc["2026Q2", "rent"] == 800.0 and not q.loc["2026Q2", "recovered"]


def test_recovers_q2_from_cumulatives():
    r = rows(
        ("08001", "A", 2026, "gener-març", 20, 600.0),
        ("08001", "A", 2026, "abril-juny", 30, np.nan),
        ("08001", "A", 2026, "gener-juny", 50, 720.0),
    )
    q = quarterly(recover_rents(r)).set_index("quarter")
    assert q.loc["2026Q2", "rent"] == pytest.approx(800.0)


def test_never_recovers_below_ten_contracts():
    r = rows(
        ("08001", "A", 2026, "gener-març", 6, np.nan),
        ("08001", "A", 2026, "abril-juny", 30, 800.0),
        ("08001", "A", 2026, "gener-juny", 36, 750.0),
    )
    q = quarterly(recover_rents(r)).set_index("quarter")
    assert np.isnan(q.loc["2026Q1", "rent"]) and not q.loc["2026Q1", "recovered"]


def test_no_recovery_when_contract_counts_do_not_add_up():
    r = rows(
        ("08001", "A", 2026, "gener-març", 20, np.nan),
        ("08001", "A", 2026, "abril-juny", 30, 800.0),
        ("08001", "A", 2026, "gener-juny", 55, 720.0),
    )
    q = quarterly(recover_rents(r)).set_index("quarter")
    assert np.isnan(q.loc["2026Q1", "rent"])


def test_entities_map_to_ine_code_and_province(tmp_path):
    p = tmp_path / "e.csv"
    p.write_text(
        "codi_municipi,municipi,comarca,provincia\n"
        '"0800760009","Arenys de Munt","Maresme",\n'
        '"0800760009","Arenys de Munt","Maresme","Barcelona"\n'
    )
    e = load_entities(p)
    assert len(e) == 1
    assert e.iloc[0].code == "08007" and e.iloc[0].province == "Barcelona"


def test_population_filters_total_series(tmp_path):
    def series(code, sexo, size, values):
        return {
            "MetaData": [
                {"T3_Variable": "Municipios", "Codigo": code},
                {"T3_Variable": "Sexo", "Codigo": sexo},
                {"T3_Variable": "Tamaño de los municipios", "Codigo": size},
            ],
            "Data": [{"Anyo": y, "Valor": v} for y, v in values],
        }

    data = [
        series("08001", "0", "0", [(2025, 100.0), (2026, 110.0)]),
        series("08001", "1", "0", [(2025, 50.0)]),  # men only: ignored
        series("99999", "0", "0", [(2025, 5.0)]),  # not a municipality of the panel
        {"Nombre": "no metadata"},
    ]
    p = tmp_path / "pop.json"
    p.write_text(json.dumps(data))
    pop = load_population(p, {"08001"})
    assert pop.to_dict("records") == [
        {"code": "08001", "year": 2025, "population": 100.0},
        {"code": "08001", "year": 2026, "population": 110.0},
    ]
