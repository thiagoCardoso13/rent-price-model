import numpy as np
import pandas as pd
import pytest

from rentmodel.backtest import (
    FINAL_TARGETS,
    FinalTestGuard,
    common_rows,
    metrics,
    run_backtest,
    scored,
)
from rentmodel.baselines import last_value, last_year_scaled


def make_panel(quarters="2022Q1", end="2025Q4"):
    qs = pd.period_range(quarters, end, freq="Q")
    rows = []
    for i, q in enumerate(qs):
        # A: steady 1% growth a quarter. B: same plus missing rent in one quarter.
        rows.append(("A", q, 50, 1000 * 1.01**i, "Barcelona"))
        rows.append(("B", q, 20, 500 * 1.01**i if str(q) != "2024Q1" else np.nan, "Girona"))
    return pd.DataFrame(rows, columns=["code", "quarter", "contracts", "rent", "province"])


def test_last_value_uses_latest_published_even_if_old():
    p = make_panel()
    hist = p[p.quarter <= pd.Period("2024Q1")]
    fc = last_value(hist, pd.Period("2024Q1"))
    # B has no rent at 2024Q1, so its 2023Q4 value is carried forward.
    assert fc["B"] == pytest.approx(500 * 1.01 ** 7)
    assert fc["A"] == pytest.approx(1000 * 1.01 ** 8)


def test_last_year_scaled_follows_the_level():
    p = make_panel()
    origin = pd.Period("2024Q4")
    fc = last_year_scaled(p[p.quarter <= origin], origin)
    # Same quarter last year times 4 quarters of 1% growth: exactly the next value here.
    assert fc["A"] == pytest.approx(1000 * 1.01 ** 12)


def test_last_year_scaled_needs_a_year_of_history():
    p = make_panel("2024Q1", "2024Q4")
    assert last_year_scaled(p, pd.Period("2024Q4")).empty


def test_forecaster_never_sees_the_target_or_later():
    p = make_panel()
    seen = []

    def spy(history, origin):
        seen.append((history.quarter.max(), origin))
        return pd.Series(dtype=float)

    run_backtest(p, {"spy": spy}, targets=[pd.Period("2024Q2"), pd.Period("2024Q3")])
    q1, q2 = pd.Period("2024Q1"), pd.Period("2024Q2")
    assert seen == [(q1, q1), (q2, q2)]


def test_final_test_period_is_guarded():
    p = make_panel()
    with pytest.raises(FinalTestGuard):
        run_backtest(p, {"a": last_value}, targets=[FINAL_TARGETS[0]])
    run_backtest(p, {"a": last_value}, targets=[FINAL_TARGETS[0]], allow_final=True)


def test_missing_actuals_are_not_scored_and_models_compared_on_common_rows():
    p = make_panel()
    res = run_backtest(
        p,
        {"last_value": last_value, "last_year_scaled": last_year_scaled},
        targets=[pd.Period("2024Q1"), pd.Period("2024Q2")],
    )
    s = scored(res)
    assert not ((s.code == "B") & (s.target == pd.Period("2024Q1"))).any()
    c = common_rows(res)
    assert c.groupby(["code", "target"]).model.nunique().eq(2).all()


def test_metrics_values():
    df = pd.DataFrame(
        {"forecast": [110.0, 180.0], "actual": [100.0, 200.0], "contracts_target": [30, 10]}
    )
    m = metrics(df)
    assert m.mae_eur == pytest.approx(15)
    assert m.mape_pct == pytest.approx(10.0)  # 10% and 10%
    assert m.weighted_mape_pct == pytest.approx(10.0)
    assert m.bias_pct == pytest.approx(0.0)  # +10% and -10%
