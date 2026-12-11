"""HTTP API: next-quarter rent forecast per Catalan municipality.

Run: PYTHONPATH=src uvicorn api.main:app. The panel path comes from RENT_PANEL
(default data/processed/panel.parquet).
"""

import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from rentmodel.serving import MODEL_NAME, NotForecastable, Predictor


class PredictRequest(BaseModel):
    code: str = Field(
        pattern=r"^\d{5}$", description="5-digit INE municipality code", examples=["08019"]
    )


class PredictResponse(BaseModel):
    code: str
    name: str
    comarca: str
    province: str
    origin_quarter: str = Field(description="last quarter of data used")
    target_quarter: str = Field(description="quarter being forecast")
    forecast_eur: float = Field(description="expected mean monthly rent of new contracts")
    interval_low_eur: float
    interval_high_eur: float
    interval_level: float
    contracts_last_quarter: int
    last_published_rent_eur: float
    last_published_quarter: str
    size_bucket: str
    model: str
    warnings: list[str]


@asynccontextmanager
async def lifespan(app: FastAPI):
    path = Path(os.environ.get("RENT_PANEL", "data/processed/panel.parquet"))
    app.state.predictor = Predictor(pd.read_parquet(path))
    yield


app = FastAPI(
    title="Catalonia rent forecast",
    description=(
        "Mean monthly rent of new rental contracts per municipality, next quarter. "
        "Municipality-level average, not the price of one flat. Source: Incasòl register, "
        "Generalitat de Catalunya (open data)."
    ),
    lifespan=lifespan,
)


@app.get("/health")
def health():
    p = app.state.predictor
    return {"status": "ok", "model": MODEL_NAME, "data_through": str(p.origin),
            "forecasting": str(p.target)}


@app.get("/municipalities")
def municipalities(q: str = ""):
    return app.state.predictor.municipalities(q)


@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
    try:
        return asdict(app.state.predictor.predict(req.code))
    except KeyError:
        raise HTTPException(404, f"unknown municipality code {req.code}") from None
    except NotForecastable as e:
        raise HTTPException(422, str(e)) from None
