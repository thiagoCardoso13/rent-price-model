# Catalonia Rent Forecast

Forecast of the average monthly rent per municipality in Catalonia for the next quarter, with data
versioning, experiment tracking and a prediction API.

**Status:** phase 1 done (ingestion and cleaning into a quarterly panel). No model yet.

**What it predicts, and what it cannot:** the open data has no property features (size, rooms,
type), so the target is the *municipality-level average rent of new contracts in a quarter*, not
the price of one flat. A rent is only published when a municipality has 10 or more new contracts
in the quarter, so small municipalities are mostly missing. See [Data notes](docs/DATA.md).

- [Plan](docs/PLAN.md)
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
```

## Licence

MIT, see [LICENSE](LICENSE).
