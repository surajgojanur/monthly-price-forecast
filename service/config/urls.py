from django.contrib import admin
from django.urls import path
from prices import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/forecast/", views.latest_forecast),
    path("api/monitor/", views.monitor),
]
