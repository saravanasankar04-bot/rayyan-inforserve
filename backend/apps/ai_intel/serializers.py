from rest_framework import serializers
from .models import AIFinding, AIReport


class AIFindingSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="related_customer.display_name", read_only=True, default="")
    customer_code = serializers.CharField(source="related_customer.customer_code", read_only=True, default="")
    reviewed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = AIFinding
        fields = [
            "id", "category", "severity", "status", "title", "explanation",
            "evidence", "recommended_actions", "confidence", "requires_human_approval",
            "source", "related_customer", "customer_name", "customer_code",
            "related_entity_type", "related_entity_id",
            "reviewed_by", "reviewed_by_name", "reviewed_at", "review_note",
            "detected_at", "updated_at",
        ]

    def get_reviewed_by_name(self, obj):
        return obj.reviewed_by.get_full_name() if obj.reviewed_by else ""


class AIReportSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = AIReport
        fields = [
            "id", "period_label", "report_type", "executive_summary",
            "highlights", "risks", "recommendations", "metrics_snapshot",
            "generated_by_ai", "created_by", "created_by_name", "created_at",
        ]

    def get_created_by_name(self, obj):
        return obj.created_by.get_full_name() if obj.created_by else "AI Scheduler"
