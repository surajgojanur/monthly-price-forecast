# Monthly price forecast

Internship task for Way2Agribusiness India: forecast average monthly prices for the next 12 months.

**Start with [price_forecast.ipynb](price_forecast.ipynb).** It answers every question in the task and also runs without the rest of this project.

## Results

- **The data has 30 copied months.** June 2021 to November 2023 repeats 2007 to 2010 exactly, so those months are treated as missing.
- **Model:** AR(1) with a long-run average, on log prices. It was chosen from 13 methods.
- **Forecast:** 15,750 in September 2025 to about 13,900 in September 2026 (likely range 10,600 to 18,100).
- **Test error:** 11.4% on average, against 12.5% for repeating the last price. Repeating the last price was still better on most start dates, so the gain is not proven.

## Files

| Path | What it is |
|---|---|
| `price_forecast.ipynb` | The submission |
| `forecaster.py` | Cleaning and the final model, written by the notebook and used by both services |
| `service/` | Django: stores prices, makes the monthly forecast, checks it against real prices |
| `api/` | FastAPI: forecast from the prices in the request |
| `data/`, `outputs/` | Supplied prices, saved ranges and the forecast |

## Run it

Needs Python 3.12.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Django, http://localhost:8000/api/forecast/ and /api/monitor/
cd service
export DJANGO_DEBUG=1
python manage.py migrate
python manage.py load_prices
python manage.py run_forecast
python manage.py runserver

# FastAPI, in a second terminal from the project root: http://localhost:8001/docs
uvicorn api.main:app --port 8001
```

Without `DJANGO_DEBUG=1`, Django needs `DJANGO_SECRET_KEY`. To add prices by hand, run `python manage.py createsuperuser` and open `/admin/`.

## Tests

```bash
pytest
cd service && DJANGO_DEBUG=1 python manage.py test
```
