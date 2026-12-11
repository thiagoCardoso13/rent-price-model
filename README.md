# Catalonia Rent Forecast

Forecast of the average monthly rent per municipality in Catalonia for the next quarter, with data
versioning, experiment tracking and a prediction API.

**Status:** phase 2 done (baselines and a leak-proof backtest). No learned model yet.

**What it predicts, and what it cannot:** the open data has no property features (size, rooms,
type), so the target is the *municipality-level average rent of new contracts in a quarter*, not
the price of one flat. A rent is only published when a municipality has 10 or more new contracts
in the quarter, so small municipalities are mostly missing. See [Data notes](docs/DATA.md).

## Baselines so far

Backtest over 2023Q3 to 2025Q2 (8 quarters, 2,412 municipality-quarters scored by both):

| Model | MAE (EUR/month) | MAPE | MAPE weighted by contracts |
|---|---|---|---|
| Last published rent | 63.44 | 9.09% | 4.56% |
| Same quarter last year, scaled by the Catalonia-wide change | 68.89 | 10.02% | 5.55% |

The simple "last value" wins, and the error is dominated by small municipalities: 14.5% MAPE under
10 contracts at the origin, 4.7% above 100. Any learned model has to beat these numbers. The
final test period (2025Q3 to 2026Q2) is untouched. Details in [Evaluation](docs/evaluation.md).

- [Plan](docs/PLAN.md)
- [Evaluation](docs/evaluation.md)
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
```

## Licence

MIT, see [LICENSE](LICENSE).
