# Catalonia Rent Forecast

Forecast of the average monthly rent per municipality in Catalonia for the next quarter, with data
versioning, experiment tracking and a prediction API.

**Status:** complete. Final test run once, report published.

**What it predicts, and what it cannot:** the open data has no property features (size, rooms,
type), so the target is the *municipality-level average rent of new contracts in a quarter*, not
the price of one flat. A rent is only published when a municipality has 10 or more new contracts
in the quarter, so small municipalities are mostly missing. See [Data notes](docs/DATA.md).

**[Read the report](https://thiagocardoso13.github.io/rent-price-model/)**

![Held-out test, where the gain is, and a live forecast](docs/demo.gif)

## Results

| Model | Backtest MAPE (8 quarters, used to choose) | Final test MAPE (4 held-out quarters, run once) |
|---|---|---|
| Last published rent | 9.09% | 8.96% |
| Same quarter last year, scaled | 10.02% | 9.19% |
| **Shrinkage toward the comarca, with market trend (chosen)** | 7.51% | **7.39%** |

On the held-out quarters (2025Q3 to 2026Q2) the chosen model cut the error by 18% against the last
published rent, was ahead in all 4 quarters, and still led (7.64% against 9.34%) when every rent I
derived for 2026Q1 was removed. Its 80% intervals covered 81% of outcomes there.

**Honest reading.** The gain is almost all in small municipalities (MAPE under 10 contracts: 14.3%
to 11.4%); for large ones, where most contracts are, last value is already close (4.7% against
4.2%). Gradient boosting tied the chosen model within noise, so the hand-built one stayed because
it is simpler. The selection rule was tightened after I saw the first run, and the backtest
intervals covered only 77% (68% for the largest municipalities), so interval calibration is not
stable. Details: [Final test](docs/final_test.md), [Evaluation](docs/evaluation.md),
[Model notes](docs/models.md).

- [Report](https://thiagocardoso13.github.io/rent-price-model/)
- [Final test](docs/final_test.md)
- [Plan](docs/PLAN.md)
- [Evaluation](docs/evaluation.md)
- [Model notes](docs/models.md)
- [Data notes](docs/DATA.md)

## Data

Rent: Incasòl rental deposit register, Generalitat de Catalunya (Departament de Territori,
Habitatge i Transició Ecològica), open data portal. Municipality names and comarca: Generalitat de
Catalunya, local entities dataset. Population: Instituto Nacional de Estadística (INE), Padrón.
The data is downloaded when the pipeline runs and is not stored in this repo.

## Development

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check . && .venv/bin/pytest -q
PYTHONPATH=src .venv/bin/python -m rentmodel.ingest   # download to data/raw
PYTHONPATH=src .venv/bin/python -m rentmodel.clean    # build data/processed/panel.parquet
PYTHONPATH=src .venv/bin/python -m rentmodel.evaluate # backtest the baselines, write docs/evaluation.md
.venv/bin/pip install -r requirements-train.txt
PYTHONPATH=src .venv/bin/python -m rentmodel.train    # all variants, MLflow, docs/models.md
PYTHONPATH=src .venv/bin/python scripts/build_report.py  # rebuild docs/index.html (needs the final test file)
```

## API

Forecast for the quarter after the latest data (now 2026Q3), for any municipality of Catalonia
that has ever had a published rent.

```bash
docker build -t rent-api .            # downloads the open data and cleans it at build time
docker run -p 8000:8000 rent-api
curl -X POST localhost:8000/predict -H 'content-type: application/json' -d '{"code":"17079"}'
```

```json
{"name": "Girona", "target_quarter": "2026Q3", "forecast_eur": 824.68,
 "interval_low_eur": 786.06, "interval_high_eur": 891.4, "interval_level": 0.8,
 "contracts_last_quarter": 618, "model": "shrinkage_k10_trend", "warnings": []}
```

Also `GET /health` and `GET /municipalities?q=girona` (find a code). Interactive docs at `/docs`.
Small municipalities (fewer than 10 contracts last quarter) get a warning, because their rent is a
noisy mean; unknown codes return 404, and municipalities that never had a published rent return
422 with the reason. Without Docker: `PYTHONPATH=src uvicorn api.main:app` after the pipeline ran.
The forecast is the chosen model; the 80% interval is calibrated on its errors over the last 8
quarters.

## Pipeline

`dvc.yaml` defines four stages: `ingest` (download), `clean`, `evaluate` (baselines) and `train`
(all variants, MLflow, intervals). `dvc.lock` records the hash of every input and output, so it
also records which snapshot of the open data the results in `docs/` came from.

```bash
PATH=.venv/bin:$PATH dvc repro                 # re-run what changed
PATH=.venv/bin:$PATH dvc repro --force ingest  # fetch fresh data, then re-run everything after it
```

The data is not stored in a DVC remote (no free one worth depending on), so `dvc pull` is not
available: `dvc repro` downloads it again. The publisher may restate past values, in which case a
fresh run gives slightly different numbers and `dvc.lock` shows it. CI runs the stages from `clean`
on synthetic raw files in the same format (`python -m rentmodel.fixture`), so it needs no network.

## Licence

MIT, see [LICENSE](LICENSE).
