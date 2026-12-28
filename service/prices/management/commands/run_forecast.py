from django.core.management.base import BaseCommand, CommandError

from prices.services import run_forecast


class Command(BaseCommand):
    help = "Retrain on all stored prices and save the next 12 months. Run once a month."

    def handle(self, *args, **options):
        try:
            model = run_forecast()
        except ValueError as e:
            raise CommandError(str(e)) from e
        self.stdout.write(
            f"trained through {model['trained_through']}, {model['months_removed']} copied months ignored"
        )
