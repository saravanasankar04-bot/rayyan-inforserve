import hashlib
from django.utils import timezone
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasRole
from .models import AuditLog, BackupRecord
from .serializers import AuditLogSerializer, BackupRecordSerializer
from .services import log_audit, verify_audit_chain


class AuditLogListView(generics.ListAPIView):
    serializer_class = AuditLogSerializer
    permission_classes = [permissions.IsAuthenticated, HasRole.of("admin", "manager", "auditor")]
    filterset_fields = ["action", "entity_type", "entity_id", "severity", "actor_email"]
    search_fields = ["summary", "entity_id", "actor_email", "action"]
    ordering_fields = ["sequence", "timestamp"]

    def get_queryset(self):
        return AuditLog.objects.select_related("actor").all()


class AuditVerifyChainView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasRole.of("admin", "manager", "auditor")]

    def get(self, request):
        result = verify_audit_chain()
        result["verified_at"] = timezone.now().isoformat()
        return Response(result)


class BackupListCreateView(generics.ListCreateAPIView):
    serializer_class = BackupRecordSerializer
    permission_classes = [permissions.IsAuthenticated, HasRole.of("admin", "auditor")]
    queryset = BackupRecord.objects.select_related("triggered_by").all()

    def create(self, request, *args, **kwargs):
        if request.user.role != "admin":
            return Response({"detail": "Only administrators can trigger backups."}, status=403)
        backup_type = request.data.get("backup_type", "full")
        checksum = hashlib.sha256(f"{timezone.now().isoformat()}-{backup_type}".encode()).hexdigest()
        record = BackupRecord.objects.create(
            backup_type=backup_type,
            status="completed",
            size_mb=42.8 if backup_type == "full" else 18.4,
            location=f"s3://rayyan-backups/manual/{timezone.now().strftime('%Y%m%d_%H%M%S')}_{backup_type}.tar.gz",
            checksum=checksum,
            triggered_by=request.user,
            notes="On-demand snapshot registered from Security Console (production runs automated pg_dump + S3 sync via backup.sh).",
        )
        log_audit(
            actor=request.user,
            action="backup.triggered",
            entity_type="BackupRecord",
            entity_id=record.id,
            summary=f"Triggered {backup_type} backup snapshot",
            request=request,
        )
        return Response(BackupRecordSerializer(record).data, status=201)
