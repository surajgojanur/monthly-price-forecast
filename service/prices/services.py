from django.conf import settings
from django.db import transaction

import forecaster

from .models import Forecast, PricePoint

MODEL_PATH = settings.PROJECT_ROOT / "outputs/model.json"


def price_series():
    rows = list(PricePoint.objects.values_list("month", "price"))
    if not rows:
        raise ValueError("no prices are stored yet: run load_prices first")
    return forecaster.to_series(*zip(*rows))


def run_forecast(model_path=MODEL_PATH):
    """Retrain on every stored price and save the next 12 months."""
    s = price_series()
    model = forecaster.train(s, model_path)
    cleaned, _ = forecaster.clean(s)
    result = forecaster.forecast(cleaned, model["widths"])
    with transaction.atomic():
        Forecast.objects.filter(trained_through=model["trained_through"]).delete()
        Forecast.objects.bulk_create(
            Forecast(trained_through=model["trained_through"], month=m.date(), **row)
            for m, row in zip(result.index, result.to_dict("records"))
        )
    return model


def monitor_report(min_checks=6):
    """Compare saved forecasts with the prices that arrived afterwards."""
    actual = dict(PricePoint.objects.values_list("month", "price"))
    checked = [(f, actual[f.month]) for f in Forecast.objects.all() if f.month in actual]
    copies = forecaster.find_copied_blocks(price_series()) if actual else []
    report = {"forecasts_checked": len(checked), "copied_months_in_data": sum(b["months"] for b in copies)}
    if not checked:
        return {**report, "status": "waiting for new prices"}
    inside = sum(f.low <= y <= f.high for f, y in checked) / len(checked)
    report["mape_percent"] = round(100 * sum(abs(y - f.price) / y for f, y in checked) / len(checked), 1)
    report["inside_range_percent"] = round(100 * inside)
    # the range is built to hold 80% of prices: far fewer means that the market has changed
    if len(checked) < min_checks:
        report["status"] = "too few checks to judge"
    else:
        report["status"] = "review the model" if inside < 0.6 else "ok"
    return report
