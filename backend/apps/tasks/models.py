from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.core.models import AuditedModel
from apps.customers.models import Customer


class Task(AuditedModel):
    TYPES = [
        ("appointment", "Appointment"),
        ("follow_up", "Follow-up"),
        ("deadline", "Deadline"),
        ("renewal", "Renewal"),
        ("review", "Internal Review"),
    ]
    PRIORITIES = [("low", "Low"), ("medium", "Medium"), ("high", "High"), ("urgent", "Urgent")]
    STATUSES = [
        ("pending", "Pending"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    title = models.CharField(max_length=220, db_index=True)
    description = models.TextField(blank=True, default="")
    task_type = models.CharField(max_length=20, choices=TYPES, default="follow_up", db_index=True)
    priority = models.CharField(max_length=20, choices=PRIORITIES, default="medium", db_index=True)
    status = models.CharField(max_length=20, choices=STATUSES, default="pending", db_index=True)
    customer = models.ForeignKey(
        Customer, null=True, blank=True, on_delete=models.CASCADE, related_name="tasks"
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_tasks",
    )
    due_at = models.DateTimeField(db_index=True)
    reminder_at = models.DateTimeField(null=True, blank=True)
    reminder_sent = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["due_at"]

    @property
    def is_overdue(self) -> bool:
        return self.status in ("pending", "in_progress") and self.due_at < timezone.now()

    def __str__(self):
        return self.title
