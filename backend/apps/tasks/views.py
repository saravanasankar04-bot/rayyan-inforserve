from django.db.models import Case, IntegerField, Q, Value, When
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import can_view_all_customers
from apps.audit.services import log_audit
from .models import Task
from .serializers import TaskSerializer


class TaskViewSet(viewsets.ModelViewSet):
    serializer_class = TaskSerializer
    filterset_fields = ["task_type", "priority", "status", "assigned_to", "customer"]
    search_fields = ["title", "description", "customer__display_name"]
    ordering_fields = ["due_at", "priority", "status", "created_at"]

    def get_queryset(self):
        qs = Task.objects.select_related("customer", "assigned_to").annotate(
            status_rank=Case(
                When(status__in=["in_progress", "pending"], then=Value(1)),
                When(status="completed", then=Value(2)),
                When(status="cancelled", then=Value(3)),
                default=Value(4),
                output_field=IntegerField(),
            ),
            priority_rank=Case(
                When(priority="urgent", then=Value(1)),
                When(priority="high", then=Value(2)),
                When(priority="medium", then=Value(3)),
                When(priority="low", then=Value(4)),
                default=Value(5),
                output_field=IntegerField(),
            ),
        )
        if not can_view_all_customers(self.request.user):
            qs = qs.filter(Q(assigned_to=self.request.user) | Q(created_by=self.request.user))
        overdue = self.request.query_params.get("overdue")
        if overdue == "true":
            qs = qs.filter(status__in=["pending", "in_progress"], due_at__lt=timezone.now())
        return qs.order_by("status_rank", "priority_rank", "due_at")

    def perform_create(self, serializer):
        task = serializer.save(
            created_by=self.request.user,
            updated_by=self.request.user,
            assigned_to=serializer.validated_data.get("assigned_to") or self.request.user,
        )
        log_audit(
            actor=self.request.user,
            action="task.created",
            entity_type="Task",
            entity_id=str(task.id),
            summary=f"Scheduled {task.task_type}: {task.title}",
            request=self.request,
        )

    def perform_update(self, serializer):
        new_status = serializer.validated_data.get("status", serializer.instance.status)
        extra = {}
        if new_status == "completed" and not serializer.instance.completed_at:
            extra["completed_at"] = timezone.now()
        task = serializer.save(updated_by=self.request.user, **extra)
        log_audit(
            actor=self.request.user,
            action="task.updated",
            entity_type="Task",
            entity_id=str(task.id),
            summary=f"Updated task '{task.title}' -> {task.status}",
            request=self.request,
        )

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        task = self.get_object()
        task.status = "completed"
        task.completed_at = timezone.now()
        task.updated_by = request.user
        task.save(update_fields=["status", "completed_at", "updated_by", "updated_at"])
        log_audit(
            actor=request.user,
            action="task.completed",
            entity_type="Task",
            entity_id=str(task.id),
            summary=f"Completed task '{task.title}'",
            request=request,
        )
        return Response(TaskSerializer(task).data)

    @action(detail=False, methods=["get"])
    def stats(self, request):
        now = timezone.now()
        qs = self.get_queryset()
        return Response(
            {
                "pending": qs.filter(status="pending").count(),
                "in_progress": qs.filter(status="in_progress").count(),
                "completed": qs.filter(status="completed").count(),
                "overdue": qs.filter(status__in=["pending", "in_progress"], due_at__lt=now).count(),
                "upcoming_renewals": qs.filter(task_type="renewal", status__in=["pending", "in_progress"]).count(),
                "due_today": qs.filter(
                    status__in=["pending", "in_progress"],
                    due_at__date=timezone.localdate(),
                ).count(),
            }
        )
