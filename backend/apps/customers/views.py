from django.db.models import Case, Count, DecimalField, IntegerField, Q, Sum, Value, When
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import HasRole, can_view_all_customers
from apps.audit.models import AuditLog
from apps.audit.services import log_audit
from .models import Customer, CustomerComplaint, CustomerContact, CustomerInteraction
from .serializers import (
    CustomerComplaintSerializer,
    CustomerContactSerializer,
    CustomerInteractionSerializer,
    CustomerSerializer,
)


class CustomerViewSet(viewsets.ModelViewSet):
    serializer_class = CustomerSerializer
    filterset_fields = ["status", "category", "customer_type", "service_type", "city", "state", "assigned_to", "industry"]
    search_fields = ["customer_code", "display_name", "company_name", "email", "phone", "gstin", "city", "primary_contact_name"]
    ordering_fields = ["customer_code", "display_name", "created_at", "updated_at", "total_billed", "total_outstanding"]

    def get_queryset(self):
        qs = Customer.objects.select_related("assigned_to", "created_by", "updated_by").annotate(
            total_billed=Coalesce(
                Sum(
                    "billing_documents__total_amount",
                    filter=Q(billing_documents__doc_type="invoice") & ~Q(billing_documents__status="cancelled"),
                ),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            total_outstanding=Coalesce(
                Sum(
                    "billing_documents__balance_due",
                    filter=Q(billing_documents__doc_type="invoice") & ~Q(billing_documents__status__in=["cancelled", "paid"]),
                ),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            document_count=Count("documents", distinct=True),
            open_complaints=Count(
                "complaints",
                filter=Q(complaints__status__in=["open", "investigating"]),
                distinct=True,
            ),
            status_rank=Case(
                When(status="active", then=Value(1)),
                When(status="at_risk", then=Value(2)),
                When(status="lead", then=Value(3)),
                When(status="inactive", then=Value(4)),
                When(status="churned", then=Value(5)),
                default=Value(6),
                output_field=IntegerField(),
            ),
        )
        user = self.request.user
        if not can_view_all_customers(user):
            qs = qs.filter(Q(assigned_to=user) | Q(created_by=user))
        return qs.order_by("status_rank", "customer_code")

    def get_permissions(self):
        if self.action == "audit_history":
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager", "auditor")()]
        if self.action in ("destroy",):
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager")()]
        if self.action in ("create", "update", "partial_update"):
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager", "sales", "support")()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        customer = serializer.save(
            created_by=self.request.user,
            updated_by=self.request.user,
            assigned_to=serializer.validated_data.get("assigned_to") or self.request.user,
        )
        log_audit(
            actor=self.request.user,
            action="customer.created",
            entity_type="Customer",
            entity_id=customer.customer_code,
            summary=f"Created customer {customer.customer_code} ({customer.display_name})",
            request=self.request,
        )

    def perform_update(self, serializer):
        old_status = serializer.instance.status
        customer = serializer.save(updated_by=self.request.user)
        log_audit(
            actor=self.request.user,
            action="customer.updated",
            entity_type="Customer",
            entity_id=customer.customer_code,
            summary=f"Updated customer {customer.customer_code}",
            changes={"old_status": old_status, "new_status": customer.status} if old_status != customer.status else {},
            request=self.request,
        )

    def perform_destroy(self, instance):
        code = instance.customer_code
        name = instance.display_name
        instance.delete()
        log_audit(
            actor=self.request.user,
            action="customer.deleted",
            entity_type="Customer",
            entity_id=code,
            summary=f"Deleted customer {code} ({name})",
            request=self.request,
            severity="warning",
        )

    @action(detail=True, methods=["get"])
    def timeline(self, request, pk=None):
        """Unified chronological activity timeline across interactions, complaints, documents, billing, and tasks."""
        customer = self.get_object()
        events = []

        for item in customer.interactions.select_related("employee").all()[:50]:
            events.append({
                "id": f"int-{item.id}",
                "kind": "interaction",
                "subtype": item.interaction_type,
                "title": item.subject,
                "description": item.summary,
                "actor": item.employee.get_full_name() if item.employee else "System",
                "timestamp": item.occurred_at.isoformat(),
                "meta": {"outcome": item.outcome},
            })

        for c in customer.complaints.select_related("assigned_to").all()[:30]:
            events.append({
                "id": f"cmp-{c.id}",
                "kind": "complaint",
                "subtype": c.priority,
                "title": f"{c.ticket_code}: {c.subject}",
                "description": c.description,
                "actor": c.assigned_to.get_full_name() if c.assigned_to else "Unassigned",
                "timestamp": c.created_at.isoformat(),
                "meta": {"status": c.status},
            })

        for d in customer.documents.select_related("created_by").all()[:30]:
            events.append({
                "id": f"doc-{d.id}",
                "kind": "document",
                "subtype": d.category,
                "title": f"Uploaded {d.title} (v{d.current_version})",
                "description": d.notes or "Document added to customer vault.",
                "actor": d.created_by.get_full_name() if d.created_by else "System",
                "timestamp": d.created_at.isoformat(),
                "meta": {"category": d.category},
            })

        for b in customer.billing_documents.select_related("created_by").all()[:40]:
            events.append({
                "id": f"bil-{b.id}",
                "kind": "billing",
                "subtype": b.doc_type,
                "title": f"{b.get_doc_type_display()} {b.document_number}",
                "description": f"Total ₹{b.total_amount:,.2f} · Balance ₹{b.balance_due:,.2f} · Status: {b.status}",
                "actor": b.created_by.get_full_name() if b.created_by else "System",
                "timestamp": b.created_at.isoformat(),
                "meta": {"status": b.status, "total_amount": float(b.total_amount)},
            })

        for t in customer.tasks.select_related("assigned_to").all()[:40]:
            events.append({
                "id": f"tsk-{t.id}",
                "kind": "task",
                "subtype": t.task_type,
                "title": t.title,
                "description": t.description or f"Due {t.due_at.strftime('%d %b %Y')}",
                "actor": t.assigned_to.get_full_name() if t.assigned_to else "Unassigned",
                "timestamp": t.due_at.isoformat(),
                "meta": {"status": t.status, "priority": t.priority},
            })

        events.sort(key=lambda e: e["timestamp"], reverse=True)
        return Response(events[:100])

    @action(detail=True, methods=["get"], permission_classes=[permissions.IsAuthenticated, HasRole.of("admin", "manager", "auditor")])
    def audit_history(self, request, pk=None):
        customer = self.get_object()
        logs = AuditLog.objects.filter(entity_id=customer.customer_code).select_related("actor")[:50]
        from apps.audit.serializers import AuditLogSerializer
        return Response(AuditLogSerializer(logs, many=True).data)


class CustomerContactViewSet(viewsets.ModelViewSet):
    serializer_class = CustomerContactSerializer
    filterset_fields = ["customer"]

    def get_queryset(self):
        qs = CustomerContact.objects.select_related("customer").all()
        user = self.request.user
        if not can_view_all_customers(user):
            qs = qs.filter(Q(customer__assigned_to=user) | Q(customer__created_by=user))
        return qs

    def get_permissions(self):
        if self.action == "destroy":
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager")()]
        if self.action in ("create", "update", "partial_update"):
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager", "sales", "support")()]
        return [permissions.IsAuthenticated()]


class CustomerInteractionViewSet(viewsets.ModelViewSet):
    serializer_class = CustomerInteractionSerializer
    filterset_fields = ["customer", "employee", "interaction_type"]
    search_fields = ["subject", "summary", "outcome"]

    def get_queryset(self):
        qs = CustomerInteraction.objects.select_related("customer", "employee").all()
        user = self.request.user
        if not can_view_all_customers(user):
            qs = qs.filter(Q(customer__assigned_to=user) | Q(customer__created_by=user) | Q(employee=user))
        return qs

    def get_permissions(self):
        if self.action == "destroy":
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager")()]
        if self.action in ("create", "update", "partial_update"):
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager", "sales", "support")()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        item = serializer.save(
            employee=serializer.validated_data.get("employee") or self.request.user,
            created_by=self.request.user,
            updated_by=self.request.user,
        )
        log_audit(
            actor=self.request.user,
            action="interaction.logged",
            entity_type="Customer",
            entity_id=item.customer.customer_code,
            summary=f"Logged {item.interaction_type}: {item.subject}",
            request=self.request,
        )


class CustomerComplaintViewSet(viewsets.ModelViewSet):
    serializer_class = CustomerComplaintSerializer
    filterset_fields = ["customer", "assigned_to", "priority", "status"]
    search_fields = ["ticket_code", "subject", "description"]

    def get_queryset(self):
        qs = CustomerComplaint.objects.select_related("customer", "assigned_to").all()
        user = self.request.user
        if not can_view_all_customers(user):
            qs = qs.filter(Q(customer__assigned_to=user) | Q(customer__created_by=user) | Q(assigned_to=user))
        return qs

    def get_permissions(self):
        if self.action == "destroy":
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager")()]
        if self.action in ("create", "update", "partial_update"):
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager", "sales", "support")()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        comp = serializer.save(
            created_by=self.request.user,
            updated_by=self.request.user,
            assigned_to=serializer.validated_data.get("assigned_to") or self.request.user,
        )
        log_audit(
            actor=self.request.user,
            action="complaint.created",
            entity_type="CustomerComplaint",
            entity_id=comp.ticket_code,
            summary=f"Opened complaint {comp.ticket_code} for {comp.customer.display_name}",
            request=self.request,
            severity="warning" if comp.priority in ("high", "critical") else "info",
        )

    def perform_update(self, serializer):
        status_val = serializer.validated_data.get("status", serializer.instance.status)
        extra = {}
        if status_val in ("resolved", "closed") and not serializer.instance.resolved_at:
            extra["resolved_at"] = timezone.now()
        comp = serializer.save(updated_by=self.request.user, **extra)
        log_audit(
            actor=self.request.user,
            action="complaint.updated",
            entity_type="CustomerComplaint",
            entity_id=comp.ticket_code,
            summary=f"Updated complaint {comp.ticket_code} -> {comp.status}",
            request=self.request,
        )
