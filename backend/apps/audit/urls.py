from django.urls import path
from .views import AuditLogListView, AuditVerifyChainView, BackupListCreateView

urlpatterns = [
    path("logs/", AuditLogListView.as_view(), name="audit-logs"),
    path("verify/", AuditVerifyChainView.as_view(), name="audit-verify"),
    path("backups/", BackupListCreateView.as_view(), name="audit-backups"),
]
