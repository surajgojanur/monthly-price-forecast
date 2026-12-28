from django.core.validators import MinValueValidator
from django.db import models


class PricePoint(models.Model):
    month = models.DateField(unique=True)
    price = models.FloatField(validators=[MinValueValidator(0.01)])

    class Meta:
        ordering = ["month"]

    def __str__(self):
        return f"{self.month:%b %Y}: {self.price:.0f}"


class Forecast(models.Model):
    """One forecast month. Old runs are kept, so that they can be compared with the real price later."""

    trained_through = models.DateField()
    month = models.DateField()
    price = models.FloatField()
    low = models.FloatField()
    high = models.FloatField()

    class Meta:
        ordering = ["trained_through", "month"]
        constraints = [models.UniqueConstraint(fields=["trained_through", "month"], name="one_forecast_per_run")]

    def __str__(self):
        return f"{self.month:%b %Y}: {self.price:.0f} (data to {self.trained_through:%b %Y})"
