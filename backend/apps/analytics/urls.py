from django.urls import path
from .views import DashboardView, ExportReportExcelView, ExportReportPDFView

urlpatterns = [
    path("dashboard/", DashboardView.as_view(), name="analytics-dashboard"),
    path("export/excel/", ExportReportExcelView.as_view(), name="analytics-export-excel"),
    path("export/pdf/", ExportReportPDFView.as_view(), name="analytics-export-pdf"),
]
