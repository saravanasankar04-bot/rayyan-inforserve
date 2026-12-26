import hashlib
import os
from django.conf import settings
from rest_framework import serializers
from .models import Document, DocumentVersion


class DocumentVersionSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = DocumentVersion
        fields = [
            "id", "version_number", "original_filename", "content_type",
            "file_size", "sha256_checksum", "change_note",
            "uploaded_by", "uploaded_by_name", "uploaded_at",
        ]

    def get_uploaded_by_name(self, obj):
        return obj.uploaded_by.get_full_name() if obj.uploaded_by else "System"


class DocumentSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.display_name", read_only=True)
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True)
    created_by_name = serializers.SerializerMethodField()
    versions = DocumentVersionSerializer(many=True, read_only=True)
    latest_version = serializers.SerializerMethodField()
    file = serializers.FileField(write_only=True, required=False)
    change_note = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = Document
        fields = [
            "id", "customer", "customer_name", "customer_code", "title", "category",
            "document_date", "current_version", "notes", "is_confidential", "tags",
            "created_by", "created_by_name", "created_at", "updated_at",
            "latest_version", "versions", "file", "change_note",
        ]
        read_only_fields = ["id", "current_version", "created_by", "created_at", "updated_at"]

    def get_created_by_name(self, obj):
        return obj.created_by.get_full_name() if obj.created_by else "System"

    def get_latest_version(self, obj):
        v = obj.versions.first()
        return DocumentVersionSerializer(v).data if v else None

    def validate_file(self, f):
        ext = os.path.splitext(f.name)[1].lower()
        if ext not in settings.ALLOWED_UPLOAD_EXTENSIONS:
            raise serializers.ValidationError(f"Unsupported file format '{ext}'.")
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if f.size > max_bytes:
            raise serializers.ValidationError(f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.")
        return f


def compute_sha256(uploaded_file) -> str:
    hasher = hashlib.sha256()
    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
    for chunk in uploaded_file.chunks():
        hasher.update(chunk)
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(pos)
    return hasher.hexdigest()
