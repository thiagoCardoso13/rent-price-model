# Catalonia Rent Forecast

Forecast of the average monthly rent per municipality in Catalonia for the next quarter, with data
versioning, experiment tracking and a prediction API.

**Status:** phase 5 done (API and container). Final test not run, report not published.

**What it predicts, and what it cannot:** the open data has no property features (size, rooms,
type), so the target is the *municipality-level average rent of new contracts in a quarter*, not
the price of one flat. A rent is only published when a municipality has 10 or more new contracts
in the quarter, so small municipalities are mostly missing. See [Data notes](docs/DATA.md).

## Results so far

Backtest over 2023Q3 to 2025Q2 (8 quarters, 2,412 municipality-quarters scored by every model):

| Model | MAE (EUR/month) | MAPE | MAPE weighted by contracts |
|---|---|---|---|
| Last published rent | 63.44 | 9.09% | 4.56% |
| Same quarter last year, scaled | 68.89 | 10.02% | 5.55% |
| Gradient boosting (best of 12 variants, squared loss) | 52.24 | 7.49% | 4.31% |
| **Shrinkage toward the comarca, with market trend (chosen)** | 52.95 | 7.51% | 4.53% |

**Honest reading.** Shrinkage and gradient boosting cut the unweighted error by about 17% against
the last published rent, almost all of it in small municipalities (MAPE under 10 contracts: 14.5%
to 11.4%). For large municipalities, where most contracts are, last value is already about as good
as anything (weighted MAPE 4.5% against 4.5%), and the top variants differ by less than the noise.
The chosen model is the hand-built one because it is simpler and as accurate. The final test period
(2025Q3 to 2026Q2) is untouched. 80% intervals cover 77% in the backtest, and only 68% for
municipalities with 100 or more contracts. Details: [Evaluation](docs/evaluation.md),
[Model notes](docs/models.md).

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
The forecast is the chosen model of the backtest; the 80% interval is calibrated on its errors over
the last 8 quarters. It has not yet been checked on the held-out final test.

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
