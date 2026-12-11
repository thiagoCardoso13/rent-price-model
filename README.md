# Catalonia Rent Forecast

Forecast of the average monthly rent per municipality in Catalonia for the next quarter, with data
versioning, experiment tracking and a prediction API.

**Status:** phase 4 done (reproducible DVC pipeline). Final test not run, API not built.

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
