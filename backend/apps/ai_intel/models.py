import uuid
from django.conf import settings
from django.db import models
from apps.customers.models import Customer


class AIFinding(models.Model):
    CATEGORIES = [
        ("duplicate_record", "Duplicate Record"),
        ("missing_data", "Missing Info / Documentation"),
        ("billing_anomaly", "Suspicious / Inconsistent Billing"),
        ("financial_risk", "Financial / Receivables Risk"),
        ("employee_workflow", "Employee Workflow Bottleneck"),
        ("customer_trend", "Customer Behaviour / Trend"),
        ("operational_risk", "Operational / Service Risk"),
    ]
    SEVERITIES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("critical", "Critical"),
    ]
    STATUSES = [
        ("open", "Pending Review"),
        ("approved", "Approved Action"),
        ("dismissed", "Dismissed"),
        ("resolved", "Resolved"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    fingerprint = models.CharField(max_length=120, unique=True, db_index=True)
    category = models.CharField(max_length=32, choices=CATEGORIES, db_index=True)
    severity = models.CharField(max_length=16, choices=SEVERITIES, default="medium", db_index=True)
    status = models.CharField(max_length=20, choices=STATUSES, default="open", db_index=True)
    title = models.CharField(max_length=250)
    explanation = models.TextField()
    evidence = models.JSONField(default=dict, blank=True)
    recommended_actions = models.JSONField(default=list, blank=True)
    confidence = models.DecimalField(max_digits=4, decimal_places=2, default=0.90)
    requires_human_approval = models.BooleanField(default=True)
    source = models.CharField(max_length=24, default="deterministic")  # deterministic | openai

    related_customer = models.ForeignKey(
        Customer, null=True, blank=True, on_delete=models.SET_NULL, related_name="ai_findings"
    )
    related_entity_type = models.CharField(max_length=60, blank=True, default="")
    related_entity_id = models.CharField(max_length=120, blank=True, default="")

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_ai_findings",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True, default="")

    detected_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-detected_at"]

    def __str__(self):
        return f"[{self.severity.upper()}] {self.title}"


class AIReport(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    period_label = models.CharField(max_length=60)
    report_type = models.CharField(max_length=30, default="weekly")  # daily | weekly | monthly | on_demand
    executive_summary = models.TextField()
    highlights = models.JSONField(default=list, blank=True)
    risks = models.JSONField(default=list, blank=True)
    recommendations = models.JSONField(default=list, blank=True)
    metrics_snapshot = models.JSONField(default=dict, blank=True)
    generated_by_ai = models.CharField(max_length=40, default="deterministic_engine")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
