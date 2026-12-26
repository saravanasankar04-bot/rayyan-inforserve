from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import AIFindingViewSet, AIReportListCreateView, RunAIAuditView

router = DefaultRouter()
router.register("findings", AIFindingViewSet, basename="ai-findings")

urlpatterns = [
    path("run-audit/", RunAIAuditView.as_view(), name="ai-run-audit"),
    path("reports/", AIReportListCreateView.as_view(), name="ai-reports"),
    path("", include(router.urls)),
]
