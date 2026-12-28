from django.conf import settings
from django.core.management.base import BaseCommand

import forecaster
from prices.models import PricePoint


class Command(BaseCommand):
    help = "Load a CSV with date and avg_monthly_price. Months that already exist are updated."

    def add_arguments(self, parser):
        parser.add_argument("csv", nargs="?", default=settings.PROJECT_ROOT / "data/monthly_prices.csv")

    def handle(self, *args, **options):
        s = forecaster.load_prices(options["csv"]).dropna()
        PricePoint.objects.bulk_create(
            [PricePoint(month=m.date(), price=p) for m, p in s.items()],
            update_conflicts=True,
            unique_fields=["month"],
            update_fields=["price"],
        )
        self.stdout.write(f"{len(s)} months loaded")
