from django.urls import path
from .views import HealthCheckView, SystemConfigView

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="health-check"),
    path("config/", SystemConfigView.as_view(), name="system-config"),
]
