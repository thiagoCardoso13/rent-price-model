import pandas as pd

from rentmodel.backtest import BACKTEST_TARGETS, run_backtest
from rentmodel.baselines import MODELS
from rentmodel.clean import build_panel
from rentmodel.fixture import make_raw


def test_fixture_goes_through_cleaning_and_backtest(tmp_path):
    make_raw(tmp_path, n_towns=40)
    panel, annual = build_panel(tmp_path)

    assert panel.quarter.min() == pd.Period("2019Q1") and panel.quarter.max() == pd.Period("2026Q2")
    assert not panel.duplicated(["code", "quarter"]).any()
    assert panel.province.notna().all() and panel.comarca.notna().all()
    assert panel.population.notna().all()
    assert annual.year.min() == 2007

    # Small towns stay missing; 2026Q1 rents of towns with 10+ contracts are recovered.
    small = panel[(panel.contracts < 10) & (panel.quarter < "2026Q1")]
    assert small.rent.isna().all()
    q1 = panel[panel.quarter == "2026Q1"]
    ok = q1[q1.contracts >= 10]
    assert ok.rent.notna().sum() > 0 and (ok.rent.notna() == ok.recovered).all()
    # A quarter cannot be recovered when the next one is hidden too (under 10 contracts).
    q2 = panel[panel.quarter == "2026Q2"].set_index("code")
    stuck = ok[ok.rent.isna()]
    assert q2.rent.reindex(stuck.code).isna().all()

    res = run_backtest(panel, MODELS, targets=BACKTEST_TARGETS[:2])
    assert set(res.model) == set(MODELS) and res.actual.notna().any()
