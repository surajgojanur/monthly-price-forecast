"""Real-time forecasts: send a price history, get the next 12 months back. Keeps no data.

Run from the project root: uvicorn api.main:app
"""
import json
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

import forecaster

MODEL = json.loads((Path(__file__).parent.parent / "outputs/model.json").read_text())
app = FastAPI(title="Monthly price forecast")


class PricePoint(BaseModel):
    date: date
    price: float = Field(gt=0, allow_inf_nan=False)


class History(BaseModel):
    prices: list[PricePoint] = Field(min_length=forecaster.MIN_MONTHS, max_length=1200)


@app.get("/health")
def health():
    return {"status": "ok", "trained_through": MODEL["trained_through"]}


@app.post("/predict")
def predict(history: History):
    try:
        s = forecaster.to_series([p.date for p in history.prices], [p.price for p in history.prices])
        if len(s) > 1200:
            raise ValueError("the history may cover at most 100 years")
        cleaned, blocks = forecaster.clean(s)
        result = forecaster.forecast(cleaned, MODEL["widths"])
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return {
        "months_ignored_as_copies": sum(b["months"] for b in blocks),
        "forecast": [{"month": m.date(), **row} for m, row in zip(result.index, result.to_dict("records"))],
    }
