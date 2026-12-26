import hashlib
import json
import uuid
from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """Append-only, SHA-256 hash-chained audit log for tamper resistance."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sequence = models.BigIntegerField(unique=True, db_index=True, editable=False)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    actor_email = models.CharField(max_length=255, blank=True, default="")
    action = models.CharField(max_length=80, db_index=True)
    entity_type = models.CharField(max_length=80, db_index=True)
    entity_id = models.CharField(max_length=120, blank=True, default="", db_index=True)
    summary = models.CharField(max_length=500, blank=True, default="")
    changes = models.JSONField(default=dict, blank=True)
    ip_address = models.CharField(max_length=64, blank=True, default="")
    user_agent = models.CharField(max_length=300, blank=True, default="")
    severity = models.CharField(
        max_length=20,
        default="info",
        choices=[("info", "Info"), ("warning", "Warning"), ("critical", "Critical")],
    )
    prev_hash = models.CharField(max_length=64, editable=False, default="0" * 64)
    entry_hash = models.CharField(max_length=64, editable=False, unique=True)

    class Meta:
        ordering = ["-sequence"]
        indexes = [
            models.Index(fields=["entity_type", "entity_id"]),
            models.Index(fields=["action", "timestamp"]),
        ]

    def compute_hash(self) -> str:
        payload = {
            "sequence": self.sequence,
            "actor_email": self.actor_email,
            "action": self.action,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "summary": self.summary,
            "changes": self.changes,
            "ip_address": self.ip_address,
            "severity": self.severity,
            "prev_hash": self.prev_hash,
        }
        canonical = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("AuditLog records are immutable and cannot be modified.")
        last = AuditLog.objects.order_by("-sequence").first()
        self.sequence = (last.sequence + 1) if last else 1
        self.prev_hash = last.entry_hash if last else "0" * 64
        self.entry_hash = self.compute_hash()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("AuditLog records are immutable and cannot be deleted.")

    def __str__(self):
        return f"#{self.sequence} {self.action} {self.entity_type}:{self.entity_id}"


class BackupRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    backup_type = models.CharField(
        max_length=30,
        choices=[("database", "Database"), ("documents", "Documents"), ("full", "Full System")],
        default="full",
    )
    status = models.CharField(
        max_length=20,
        choices=[("completed", "Completed"), ("failed", "Failed"), ("running", "Running")],
        default="completed",
    )
    size_mb = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    location = models.CharField(max_length=255, default="s3://rayyan-backups/auto")
    checksum = models.CharField(max_length=64, blank=True, default="")
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
