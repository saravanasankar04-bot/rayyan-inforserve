from rest_framework import serializers
from .models import AuditLog, BackupRecord


class AuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "sequence",
            "timestamp",
            "actor",
            "actor_email",
            "actor_name",
            "action",
            "entity_type",
            "entity_id",
            "summary",
            "changes",
            "ip_address",
            "user_agent",
            "severity",
            "prev_hash",
            "entry_hash",
        ]

    def get_actor_name(self, obj):
        if obj.actor:
            return obj.actor.get_full_name() or obj.actor.email
        return obj.actor_email or "System"


class BackupRecordSerializer(serializers.ModelSerializer):
    triggered_by_name = serializers.SerializerMethodField()

    class Meta:
        model = BackupRecord
        fields = [
            "id",
            "created_at",
            "backup_type",
            "status",
            "size_mb",
            "location",
            "checksum",
            "triggered_by",
            "triggered_by_name",
            "notes",
        ]

    def get_triggered_by_name(self, obj):
        return obj.triggered_by.get_full_name() if obj.triggered_by else "Automated Scheduler"
