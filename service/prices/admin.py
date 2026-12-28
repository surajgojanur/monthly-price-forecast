from django.contrib import admin

from .models import Forecast, PricePoint

admin.site.register(PricePoint, list_display=["month", "price"])
admin.site.register(Forecast, list_display=["month", "price", "low", "high", "trained_through"])
