from django.db.models import Q
from django.http import FileResponse
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.accounts.permissions import HasRole, can_view_all_customers
from apps.audit.services import log_audit
from .models import Document, DocumentVersion
from .serializers import DocumentSerializer, DocumentVersionSerializer, compute_sha256


class DocumentViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_fields = ["customer", "category", "is_confidential", "document_date"]
    search_fields = ["title", "notes", "customer__display_name", "customer__customer_code"]
    ordering_fields = ["document_date", "created_at", "title"]

    def get_queryset(self):
        qs = Document.objects.select_related("customer", "created_by").prefetch_related("versions__uploaded_by")
        user = self.request.user
        if not can_view_all_customers(user):
            qs = qs.filter(Q(customer__assigned_to=user) | Q(created_by=user))
        date_from = self.request.query_params.get("date_from")
        date_to = self.request.query_params.get("date_to")
        if date_from:
            qs = qs.filter(document_date__gte=date_from)
        if date_to:
            qs = qs.filter(document_date__lte=date_to)
        return qs

    def get_permissions(self):
        if self.action == "destroy":
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager")()]
        if self.action in ("create", "update", "partial_update", "upload_version"):
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager", "sales", "finance", "support")()]
        return [permissions.IsAuthenticated()]

    def create(self, request, *args, **kwargs):
        data = request.data.copy()
        if not data.get("document_date"):
            data["document_date"] = timezone.now().date().isoformat()
        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        uploaded_file = serializer.validated_data.pop("file", None)
        change_note = serializer.validated_data.pop("change_note", "Initial upload")
        if not uploaded_file:
            return Response({"file": ["A document file is required."]}, status=status.HTTP_400_BAD_REQUEST)

        doc = Document.objects.create(
            created_by=request.user,
            updated_by=request.user,
            current_version=1,
            **serializer.validated_data,
        )
        checksum = compute_sha256(uploaded_file)
        DocumentVersion.objects.create(
            document=doc,
            version_number=1,
            file=uploaded_file,
            original_filename=uploaded_file.name,
            content_type=getattr(uploaded_file, "content_type", "") or "application/octet-stream",
            file_size=uploaded_file.size,
            sha256_checksum=checksum,
            change_note=change_note or "Initial upload",
            uploaded_by=request.user,
        )
        log_audit(
            actor=request.user,
            action="document.uploaded",
            entity_type="Document",
            entity_id=str(doc.id),
            summary=f"Uploaded '{doc.title}' (v1) for {doc.customer.customer_code}",
            changes={"filename": uploaded_file.name, "sha256": checksum[:16]},
            request=request,
        )
        return Response(DocumentSerializer(doc).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="upload-version")
    def upload_version(self, request, pk=None):
        doc = self.get_object()
        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            return Response({"file": ["Please attach a file for the new version."]}, status=400)
        # validate using serializer helper
        DocumentSerializer().validate_file(uploaded_file)
        change_note = (request.data.get("change_note") or "").strip() or f"Updated to version {doc.current_version + 1}"
        next_ver = doc.current_version + 1
        checksum = compute_sha256(uploaded_file)
        version = DocumentVersion.objects.create(
            document=doc,
            version_number=next_ver,
            file=uploaded_file,
            original_filename=uploaded_file.name,
            content_type=getattr(uploaded_file, "content_type", "") or "application/octet-stream",
            file_size=uploaded_file.size,
            sha256_checksum=checksum,
            change_note=change_note,
            uploaded_by=request.user,
        )
        doc.current_version = next_ver
        doc.updated_by = request.user
        doc.save(update_fields=["current_version", "updated_by", "updated_at"])
        log_audit(
            actor=request.user,
            action="document.version_uploaded",
            entity_type="Document",
            entity_id=str(doc.id),
            summary=f"Uploaded v{next_ver} of '{doc.title}'",
            changes={"version": next_ver, "filename": uploaded_file.name, "sha256": checksum[:16]},
            request=request,
        )
        return Response(DocumentVersionSerializer(version).data, status=201)

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        doc = self.get_object()
        ver_num = request.query_params.get("version")
        qs = doc.versions.all()
        version = qs.filter(version_number=ver_num).first() if ver_num else qs.first()
        if not version or not version.file:
            return Response({"detail": "File version not found."}, status=404)
        log_audit(
            actor=request.user,
            action="document.downloaded",
            entity_type="Document",
            entity_id=str(doc.id),
            summary=f"Downloaded '{doc.title}' v{version.version_number}",
            request=request,
        )
        response = FileResponse(
            version.file.open("rb"),
            content_type=version.content_type or "application/octet-stream",
        )
        response["Content-Disposition"] = f'attachment; filename="{version.original_filename}"'
        return response
