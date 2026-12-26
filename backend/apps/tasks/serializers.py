from rest_framework import serializers
from .models import Task


class TaskSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.display_name", read_only=True, default="")
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True, default="")
    assigned_to_name = serializers.SerializerMethodField()
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = Task
        fields = [
            "id", "title", "description", "task_type", "priority", "status",
            "customer", "customer_name", "customer_code",
            "assigned_to", "assigned_to_name",
            "due_at", "reminder_at", "reminder_sent", "completed_at",
            "is_overdue", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "reminder_sent", "completed_at", "is_overdue", "created_at", "updated_at"]

    def get_assigned_to_name(self, obj):
        return obj.assigned_to.get_full_name() if obj.assigned_to else "Unassigned"
