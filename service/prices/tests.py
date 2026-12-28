import tempfile
from datetime import date
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from django.conf import settings
from django.core.management import CommandError, call_command
from django.test import TestCase

from . import services
from .models import Forecast, PricePoint


class PricesTest(TestCase):
    def setUp(self):
        # keep the real outputs/model.json out of the tests
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        run = services.run_forecast
        p = patch(
            "prices.management.commands.run_forecast.run_forecast",
            lambda: run(Path(folder.name) / "model.json"),
        )
        p.start()
        self.addCleanup(p.stop)

    def run_all(self):
        call_command("load_prices", stdout=StringIO())
        call_command("run_forecast", stdout=StringIO())

    def test_forecast_needs_prices(self):
        self.assertEqual(self.client.get("/api/forecast/").status_code, 404)
        with self.assertRaises(CommandError):
            call_command("run_forecast", stdout=StringIO())

    def test_load_and_forecast_match_the_notebook(self):
        self.run_all()
        self.run_all()  # running twice must not repeat rows
        self.assertEqual((PricePoint.objects.count(), Forecast.objects.count()), (249, 12))
        data = self.client.get("/api/forecast/").json()
        saved = pd.read_csv(settings.PROJECT_ROOT / "outputs/forecast.csv")
        self.assertEqual(data["trained_through"], "2025-09-01")
        self.assertEqual([r["month"] for r in data["forecast"]], list(saved.month))
        for row, price in zip(data["forecast"], saved.price):
            self.assertAlmostEqual(row["price"], price, delta=1)
        self.assertEqual(self.client.post("/api/forecast/").status_code, 405)

    def test_monitor(self):
        self.run_all()
        report = self.client.get("/api/monitor/").json()
        self.assertEqual((report["status"], report["copied_months_in_data"]), ("waiting for new prices", 30))

        forecasts = list(Forecast.objects.all()[:6])
        for f in forecasts:
            PricePoint.objects.create(month=f.month, price=f.price)
        report = self.client.get("/api/monitor/").json()
        self.assertEqual((report["status"], report["mape_percent"]), ("ok", 0.0))

        for f in forecasts:
            PricePoint.objects.filter(month=f.month).update(price=f.high * 2)
        report = self.client.get("/api/monitor/").json()
        self.assertEqual((report["status"], report["inside_range_percent"]), ("review the model", 0))

    def test_new_month_moves_the_forecast_and_keeps_the_old_one(self):
        self.run_all()
        PricePoint.objects.create(month=date(2025, 10, 1), price=16000)
        call_command("run_forecast", stdout=StringIO())
        self.assertEqual(Forecast.objects.count(), 24)
        self.assertEqual(self.client.get("/api/forecast/").json()["forecast"][0]["month"], "2025-11-01")
