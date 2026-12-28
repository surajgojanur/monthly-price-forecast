from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import app

ROOT = Path(__file__).parent.parent
client = TestClient(app)


@pytest.fixture
def prices():
    df = pd.read_csv(ROOT / "data/monthly_prices.csv")
    return [{"date": d, "price": p} for d, p in zip(df.date, df.avg_monthly_price)]


def test_predict_gives_the_saved_forecast(prices):
    r = client.post("/predict", json={"prices": prices}).json()
    saved = pd.read_csv(ROOT / "outputs/forecast.csv")
    assert r["months_ignored_as_copies"] == 30
    assert [f["month"] for f in r["forecast"]] == list(saved.month)
    assert [f["price"] for f in r["forecast"]] == pytest.approx(list(saved.price), abs=1)


def test_a_higher_last_price_raises_the_forecast(prices):
    before = client.post("/predict", json={"prices": prices}).json()["forecast"][0]["price"]
    prices[-1]["price"] = 17000
    assert client.post("/predict", json={"prices": prices}).json()["forecast"][0]["price"] > before


@pytest.mark.parametrize(
    "change",
    [
        lambda p: p[:10],
        lambda p: p + [p[-1]],
        lambda p: [{**p[0], "price": -1}, *p[1:]],
        lambda p: [{**p[0], "date": "not a date"}, *p[1:]],
        lambda p: [{**p[0], "date": "0001-01-01"}, *p[1:]],
        lambda p: [{**p[0], "date": "2005-01-15"}, *p[1:]],
    ],
    ids=["too short", "repeated month", "negative price", "bad date", "very old date", "not first of month"],
)
def test_bad_requests_get_422(prices, change):
    assert client.post("/predict", json={"prices": change(prices)}).status_code == 422
