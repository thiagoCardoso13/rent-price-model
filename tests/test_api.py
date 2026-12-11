import os

import pytest
from api.main import PredictResponse, app
from fastapi.testclient import TestClient

from rentmodel.clean import build_panel
from rentmodel.fixture import make_raw


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    d = tmp_path_factory.mktemp("raw")
    make_raw(d, n_towns=60)
    panel, _ = build_panel(d)
    path = d / "panel.parquet"
    panel.to_parquet(path)
    os.environ["RENT_PANEL"] = str(path)
    with TestClient(app) as c:
        c.panel = panel
        yield c


def test_health(client):
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["forecasting"] == "2026Q3" and h["data_through"] == "2026Q2"


def test_predict_contract(client):
    code = client.get("/municipalities").json()[0]["code"]
    towns = [m["code"] for m in client.get("/municipalities").json() if m["forecastable"]]
    r = client.post("/predict", json={"code": towns[0]})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == set(PredictResponse.model_fields)
    assert body["interval_low_eur"] < body["forecast_eur"] < body["interval_high_eur"]
    assert body["target_quarter"] == "2026Q3" and body["origin_quarter"] == "2026Q2"
    assert body["interval_level"] == 0.8 and body["model"] == "shrinkage_k10_trend"
    assert body["forecast_eur"] > 0 and code


def test_unknown_municipality_is_404(client):
    assert client.post("/predict", json={"code": "99999"}).status_code == 404


@pytest.mark.parametrize("bad", ["abc", "8019", "080190", "", None])
def test_bad_code_is_422(client, bad):
    assert client.post("/predict", json={"code": bad}).status_code == 422
    assert client.post("/predict", json={}).status_code == 422


def test_small_municipality_gets_a_warning(client):
    last = client.panel[client.panel.quarter == "2026Q2"].set_index("code").contracts
    small = [
        m["code"]
        for m in client.get("/municipalities").json()
        if m["forecastable"] and last.get(m["code"], 0) < 10
    ]
    assert small, "the fixture should contain a small forecastable municipality"
    body = client.post("/predict", json={"code": small[0]}).json()
    assert any("small municipality" in w for w in body["warnings"])
    large = client.post("/predict", json={"code": last.idxmax()}).json()
    assert not any("small municipality" in w for w in large["warnings"])


def test_never_published_municipality_is_explained(client):
    never = [m["code"] for m in client.get("/municipalities").json() if not m["forecastable"]]
    if never:
        r = client.post("/predict", json={"code": never[0]})
        assert r.status_code == 422 and "never had a published rent" in r.json()["detail"]


def test_municipality_search(client):
    allm = client.get("/municipalities").json()
    hit = client.get("/municipalities", params={"q": allm[0]["name"][:5]}).json()
    assert any(m["code"] == allm[0]["code"] for m in hit)
