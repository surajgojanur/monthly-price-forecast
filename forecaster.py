"""Cleaning and forecasting for the monthly price series. Imported by the notebook, Django and FastAPI."""
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

HORIZON = 12
MIN_MONTHS = 60


def load_prices(source):
    """Read a CSV with date and avg_monthly_price into a monthly series. Absent months become NaN."""
    df = pd.read_csv(source, parse_dates=["date"])
    return to_series(df["date"], df["avg_monthly_price"])


def to_series(dates, prices):
    s = pd.Series(np.asarray(prices, dtype=float), index=pd.DatetimeIndex(dates), name="price")
    s = s.sort_index()
    if s.index.has_duplicates:
        raise ValueError("a month appears more than once")
    if (s.index.day != 1).any():
        raise ValueError("dates must be the first day of a month")
    if (s <= 0).any() or np.isinf(s).any():
        raise ValueError("prices must be positive numbers")
    return s.asfreq("MS")


def find_copied_blocks(s, min_run=6, min_distinct=5):
    """Find later stretches that repeat an earlier stretch exactly, month after month.

    A real price can return to an old value, but not follow the same path to the rupee for half a year.
    min_distinct stops a flat price from being reported as a copy.
    """
    v, blocks, j = s.to_numpy(), [], 1
    while j < len(v):
        best, source = 0, None
        for i in range(j):
            k = 0
            while j + k < len(v) and v[i + k] == v[j + k]:
                k += 1
            if k > best:
                best, source = k, i
        if best >= min_run and len(set(v[j : j + best])) >= min_distinct:
            blocks.append(
                {
                    "copy_start": s.index[j],
                    "copy_end": s.index[j + best - 1],
                    "source_start": s.index[source],
                    "source_end": s.index[source + best - 1],
                    "months": best,
                }
            )
            j += best
        else:
            j += 1
    return blocks


def clean(s):
    """Return the series with copied blocks set to missing, and the list of blocks."""
    blocks, out = find_copied_blocks(s), s.copy()
    for b in blocks:
        out[b["copy_start"] : b["copy_end"]] = np.nan
    return out, blocks


def fit(s):
    """AR(1) with a constant on log prices. The Kalman filter skips missing months, so nothing is filled in."""
    if s.notna().sum() < MIN_MONTHS:
        raise ValueError(f"at least {MIN_MONTHS} months of prices are needed")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return SARIMAX(np.log(s), order=(1, 0, 0), trend="c").fit(disp=0)


def point_forecast(s, horizon=HORIZON):
    return np.exp(fit(s).forecast(horizon))


def calibrate(s, first_origin=84, coverage=0.8):
    """Interval half-widths (log scale) per horizon, from the errors of past forecasts."""
    errors = [[] for _ in range(HORIZON)]
    for end in range(first_origin, len(s)):
        history, future = s.iloc[:end], s.iloc[end : end + HORIZON]
        if np.isnan(history.iloc[-1]):
            continue
        for h, (p, y) in enumerate(zip(point_forecast(history, len(future)), future)):
            if not np.isnan(y):
                errors[h].append(abs(np.log(y / p)))
    if min(map(len, errors)) < 20:
        raise ValueError("not enough history to measure the forecast error")
    # an interval should never get narrower further ahead
    return np.maximum.accumulate([np.quantile(e, coverage) for e in errors]).tolist()


def forecast(s, widths):
    """Point forecast with a low and a high price for each of the next 12 months."""
    p, w = point_forecast(s), np.asarray(widths)
    out = pd.DataFrame({"price": p, "low": p * np.exp(-w), "high": p * np.exp(w)})
    out.index.name = "month"
    return out.round(0)


def train(s, path):
    """Clean, measure the intervals and save them, so that a web request only has to run a quick fit."""
    cleaned, blocks = clean(s)
    model = {
        "trained_through": str(cleaned.last_valid_index().date()),
        "widths": calibrate(cleaned),
        "months_removed": sum(b["months"] for b in blocks),
    }
    Path(path).write_text(json.dumps(model, indent=2) + "\n")
    return model
