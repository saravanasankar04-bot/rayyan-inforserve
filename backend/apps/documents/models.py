import os
import uuid
from django.conf import settings
from django.db import models
from apps.core.models import AuditedModel
from apps.customers.models import Customer


def document_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    code = instance.document.customer.customer_code if instance.document.customer else "general"
    return f"documents/{code}/{instance.document.id}/v{instance.version_number}_{uuid.uuid4().hex[:8]}{ext}"


class Document(AuditedModel):
    CATEGORIES = [
        ("agreement", "Agreement / Contract"),
        ("kyc", "KYC / Tax Document"),
        ("invoice", "Invoice"),
        ("receipt", "Receipt"),
        ("quotation", "Quotation"),
        ("image", "Image / Photo"),
        ("report", "Report"),
        ("other", "Other"),
    ]

    customer = models.ForeignKey(
        Customer, on_delete=models.CASCADE, related_name="documents"
    )
    title = models.CharField(max_length=220, db_index=True)
    category = models.CharField(max_length=30, choices=CATEGORIES, default="other", db_index=True)
    document_date = models.DateField(db_index=True)
    current_version = models.PositiveIntegerField(default=1)
    notes = models.TextField(blank=True, default="")
    is_confidential = models.BooleanField(default=False)
    tags = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-document_date", "-created_at"]

    def __str__(self):
        return f"{self.title} (v{self.current_version})"


class DocumentVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="versions")
    version_number = models.PositiveIntegerField()
    file = models.FileField(upload_to=document_upload_path)
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=120, blank=True, default="application/octet-stream")
    file_size = models.BigIntegerField(default=0)
    sha256_checksum = models.CharField(max_length=64, blank=True, default="")
    change_note = models.CharField(max_length=300, blank=True, default="Initial upload")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version_number"]
        unique_together = ("document", "version_number")
