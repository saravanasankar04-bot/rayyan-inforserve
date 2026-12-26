from django.utils import timezone
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasRole
from apps.audit.services import log_audit
from .engine import generate_ai_business_report, run_ai_audit
from .models import AIFinding, AIReport
from .serializers import AIFindingSerializer, AIReportSerializer


class AIFindingViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AIFindingSerializer
    permission_classes = [permissions.IsAuthenticated, HasRole.of("admin", "manager", "finance", "auditor")]
    filterset_fields = ["category", "severity", "status", "related_customer"]
    search_fields = ["title", "explanation", "related_entity_id"]
    ordering_fields = ["detected_at", "severity", "confidence"]

    def get_queryset(self):
        return AIFinding.objects.select_related("related_customer", "reviewed_by").all()

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        if request.user.role not in ("admin", "manager"):
            return Response(
                {"detail": "Authorised approval (Admin or Manager role) is required for AI findings."},
                status=status.HTTP_403_FORBIDDEN,
            )
        finding = self.get_object()
        decision = request.data.get("decision")
        if decision not in ("approved", "dismissed", "resolved", "open"):
            return Response({"detail": "Invalid decision. Use approved, dismissed, resolved, or open."}, status=400)
        note = (request.data.get("note") or "").strip()
        finding.status = decision
        finding.reviewed_by = request.user
        finding.reviewed_at = timezone.now()
        finding.review_note = note
        finding.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note", "updated_at"])

        log_audit(
            actor=request.user,
            action=f"ai_finding.{decision}",
            entity_type="AIFinding",
            entity_id=str(finding.id),
            summary=f"Human review '{decision}' on AI finding: {finding.title}",
            changes={"decision": decision, "note": note, "severity": finding.severity},
            request=request,
            severity="warning" if finding.severity in ("high", "critical") else "info",
        )
        return Response(AIFindingSerializer(finding).data)


class RunAIAuditView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasRole.of("admin", "manager", "auditor")]

    def post(self, request):
        result = run_ai_audit()
        log_audit(
            actor=request.user,
            action="ai.audit_executed",
            entity_type="AIEngine",
            entity_id="audit",
            summary=f"Executed AI business audit ({result['new_findings_created']} new findings)",
            changes=result,
            request=request,
        )
        return Response(result)


class AIReportListCreateView(generics.ListCreateAPIView):
    serializer_class = AIReportSerializer
    permission_classes = [permissions.IsAuthenticated, HasRole.of("admin", "manager", "finance", "auditor")]
    queryset = AIReport.objects.select_related("created_by").all()

    def create(self, request, *args, **kwargs):
        if request.user.role not in ("admin", "manager", "auditor"):
            return Response(
                {"detail": "Only Admin, Manager, or Auditor roles can generate new AI reports."},
                status=status.HTTP_403_FORBIDDEN,
            )
        report_type = request.data.get("report_type", "on_demand")
        report = generate_ai_business_report(report_type=report_type, created_by=request.user)
        log_audit(
            actor=request.user,
            action="ai.report_generated",
            entity_type="AIReport",
            entity_id=str(report.id),
            summary=f"Generated AI report: {report.period_label}",
            request=request,
        )
        return Response(AIReportSerializer(report).data, status=201)
