import numpy as np
import pandas as pd
import pytest

from rentmodel.features import FEATURES, make_features
from rentmodel.intervals import MIN_CALIBRATION, coverage_table, interval_factors
from rentmodel.models import gradient_boosting, shrinkage, training_set
from rentmodel.train import choose


def make_panel(n_towns=12, start="2019Q1", end="2024Q4", seed=0):
    rng = np.random.default_rng(seed)
    qs = pd.period_range(start, end, freq="Q")
    rows = []
    for i in range(n_towns):
        base = 400 + 60 * i
        for j, q in enumerate(qs):
            rent = base * 1.01**j * np.exp(rng.normal(0, 0.03))
            rows.append((f"0800{i:02d}", q, 40 + 10 * i, rent, "Barcelona", f"C{i % 3}", 5000.0))
    return pd.DataFrame(
        rows,
        columns=["code", "quarter", "contracts", "rent", "province", "comarca", "population"],
    )


def test_features_refuse_future_rows():
    p = make_panel()
    with pytest.raises(ValueError):
        make_features(p, pd.Period("2023Q1"))


def test_features_do_not_change_when_the_future_changes():
    p = make_panel()
    origin = pd.Period("2023Q2")
    a = make_features(p[p.quarter <= origin], origin)
    q = p.copy()
    q.loc[q.quarter > origin, "rent"] *= 3  # wreck everything after the origin
    b = make_features(q[q.quarter <= origin], origin)
    pd.testing.assert_frame_equal(a, b)
    assert set(FEATURES) <= set(a.columns)


def test_training_set_only_uses_outcomes_known_at_the_origin():
    p = make_panel()
    origin = pd.Period("2023Q2")
    t = training_set(p[p.quarter <= origin], origin)
    assert t.target.max() == origin  # the newest outcome is the origin quarter itself
    assert t.y.notna().all()


def test_gradient_boosting_forecasts_do_not_depend_on_the_future():
    p = make_panel()
    origin = pd.Period("2023Q2")
    fc = gradient_boosting(max_iter=20)
    a = fc(p[p.quarter <= origin], origin)
    q = p.copy()
    q.loc[q.quarter > origin, "rent"] = 1.0
    b = fc(q[q.quarter <= origin], origin)
    pd.testing.assert_series_equal(a, b)
    assert len(a) == 12 and (a > 0).all()


def test_gradient_boosting_skips_when_there_is_too_little_history():
    p = make_panel(end="2020Q4")
    assert gradient_boosting()(p, pd.Period("2020Q4")).empty


def test_shrinkage_pulls_small_towns_toward_their_comarca():
    p = make_panel()
    origin = pd.Period("2024Q4")
    h = p[p.quarter <= origin].copy()
    town = "080000"
    h.loc[(h.code == town) & (h.quarter == origin), ["rent", "contracts"]] = (2000.0, 10)
    f0 = shrinkage(k=0, trend=False)(h, origin)[town]
    f1 = shrinkage(k=100, trend=False)(h, origin)[town]
    comarca_mean = h[(h.comarca == "C0") & (h.quarter > origin - 4)].rent.mean()
    assert abs(f1 - comarca_mean) < abs(f0 - comarca_mean)


def test_choose_applies_weighted_filter_and_simplicity_margin():
    table = pd.DataFrame(
        {
            "mape_pct": [9.0, 7.0, 7.03, 7.5],
            "weighted_mape_pct": [4.5, 4.9, 4.4, 4.4],  # last_value, fails, simple, complex
        },
        index=["last_value", "bad_weighted", "simple", "complex"],
    )
    rank = {"last_value": 0, "bad_weighted": 1, "simple": 1, "complex": 2}
    assert choose(table, rank) == "simple"
    table.loc["complex", "mape_pct"] = 6.9  # clearly better than simple: complexity is worth it
    assert choose(table, rank) == "complex"


def _errors(n, size_contracts, spread, seed=1):
    rng = np.random.default_rng(seed)
    forecast = np.full(n, 1000.0)
    return pd.DataFrame(
        {
            "forecast": forecast,
            "actual": forecast * np.exp(rng.normal(0, spread, n)),
            "contracts_origin": size_contracts,
        }
    )


def test_interval_factors_are_wider_for_noisier_buckets():
    cal = pd.concat([_errors(200, 5, 0.15), _errors(200, 200, 0.03)])
    f = interval_factors(cal)
    width = f.hi - f.lo
    assert width["<10"] > 3 * width["100+"]
    assert (f.lo < 1).all() and (f.hi > 1).all()


def test_interval_factors_missing_bucket_borrows_widest():
    f = interval_factors(_errors(MIN_CALIBRATION + 5, 5, 0.1))
    assert set(f.index) >= {"<10", "10-29", "30-99", "100+"}
    assert f.loc["100+", "hi"] == f.loc["<10", "hi"]


def test_coverage_table_counts_inside_the_interval():
    df = _errors(100, 5, 0.1)
    df["size"] = pd.Categorical(["<10"] * 100, categories=["<10", "10-29", "30-99", "100+"])
    df["lo"], df["hi"] = df.actual * 0.99, df.actual * 1.01
    df.loc[:9, "hi"] = df.actual - 1  # 10 misses
    assert coverage_table(df).loc["all", "coverage_pct"] == pytest.approx(90.0)


def test_features_survive_an_origin_quarter_without_any_rent():
    p = make_panel()
    origin = pd.Period("2024Q4")
    p.loc[p.quarter == origin, "rent"] = np.nan  # nothing published at the origin
    f = make_features(p[p.quarter <= origin], origin)
    assert len(f) == 12 and f.province_growth.isna().all() and f.market_growth.isna().all()
    assert shrinkage()(p[p.quarter <= origin], origin).notna().all()
