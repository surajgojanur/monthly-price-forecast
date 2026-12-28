from django.http import JsonResponse
from django.views.decorators.http import require_GET

from .models import Forecast
from .services import monitor_report


@require_GET
def latest_forecast(request):
    last = Forecast.objects.order_by("-trained_through").first()
    if last is None:
        return JsonResponse({"error": "no forecast has been made yet"}, status=404)
    rows = Forecast.objects.filter(trained_through=last.trained_through)
    return JsonResponse(
        {"trained_through": last.trained_through, "forecast": list(rows.values("month", "price", "low", "high"))}
    )


@require_GET
def monitor(request):
    return JsonResponse(monitor_report())
