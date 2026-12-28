import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import forecaster

ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def raw():
    return forecaster.load_prices(ROOT / "data/monthly_prices.csv")


def test_finds_exactly_the_copied_months(raw):
    cleaned, blocks = forecaster.clean(raw)
    assert [b["months"] for b in blocks] == [19, 11]
    missing = cleaned.index[cleaned.isna()]
    assert (missing[0], missing[-1], len(missing)) == (pd.Timestamp("2021-06-01"), pd.Timestamp("2023-11-01"), 30)
    assert raw.notna().all(), "the input must not be changed"


def test_flat_and_random_prices_are_not_called_copies():
    months = pd.date_range("2010-01-01", periods=120, freq="MS")
    walk = np.random.default_rng(1).normal(0, 100, 120).cumsum().round() + 5000
    assert forecaster.find_copied_blocks(pd.Series(100.0, index=months)) == []
    assert forecaster.find_copied_blocks(pd.Series(walk, index=months)) == []


def test_copied_values_do_not_change_the_forecast(raw):
    other = raw.copy()
    other["2021-06":"2023-11"] = np.nan
    a, b = forecaster.point_forecast(forecaster.clean(raw)[0]), forecaster.point_forecast(other)
    pd.testing.assert_series_equal(a, b)


def test_forecast_months_and_ranges(raw):
    widths = json.loads((ROOT / "outputs/model.json").read_text())["widths"]
    f = forecaster.forecast(forecaster.clean(raw)[0], widths)
    assert list(f.index) == list(pd.date_range("2025-10-01", periods=12, freq="MS"))
    assert ((f.low < f.price) & (f.price < f.high)).all()
    assert widths == sorted(widths)
    saved = pd.read_csv(ROOT / "outputs/forecast.csv", index_col="month", parse_dates=True)
    np.testing.assert_allclose(f, saved, atol=1)


def test_model_recovers_a_known_process():
    rng, x = np.random.default_rng(0), [9.0]
    for _ in range(1500):
        x.append(9 + 0.8 * (x[-1] - 9) + rng.normal(0, 0.05))
    s = pd.Series(np.exp(x), index=pd.date_range("1900-01-01", periods=len(x), freq="MS"))
    params = forecaster.fit(s).params
    assert params["ar.L1"] == pytest.approx(0.8, abs=0.05)
    assert params["intercept"] / (1 - params["ar.L1"]) == pytest.approx(9, abs=0.05)


@pytest.mark.parametrize(
    "dates, prices",
    [(["2020-01-01", "2020-01-01"], [1, 2]), (["2020-01-15"], [1]), (["2020-01-01"], [0]), (["2020-01-01"], [-5])],
)
def test_bad_input_is_refused(dates, prices):
    with pytest.raises(ValueError):
        forecaster.to_series(dates, prices)


def test_short_history_is_refused(raw):
    with pytest.raises(ValueError, match="60 months"):
        forecaster.point_forecast(raw[:59])


def test_notebook_holds_the_same_code_and_ran_without_errors():
    cells = json.loads((ROOT / "price_forecast.ipynb").read_text())["cells"]
    source = ["".join(c["source"]) for c in cells if c["cell_type"] == "code"]
    module = next(s for s in source if s.startswith("%%writefile forecaster.py\n"))
    assert module.split("\n", 1)[1].strip() == (ROOT / "forecaster.py").read_text().strip()
    counts = [c["execution_count"] for c in cells if c["cell_type"] == "code"]
    assert counts == list(range(1, len(counts) + 1))
    assert not [o for c in cells for o in c.get("outputs", []) if o["output_type"] == "error"]
