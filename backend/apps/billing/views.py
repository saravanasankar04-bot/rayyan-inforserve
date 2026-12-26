from datetime import timedelta
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import HasRole, can_view_all_customers
from apps.audit.services import log_audit
from .models import BillingDocument, BillingLineItem, Expense, Payment
from .pdf import generate_billing_pdf
from .serializers import BillingDocumentSerializer, ExpenseSerializer, PaymentSerializer


class BillingDocumentViewSet(viewsets.ModelViewSet):
    serializer_class = BillingDocumentSerializer
    filterset_fields = ["doc_type", "status", "customer", "is_gst_applicable", "is_interstate"]
    search_fields = ["document_number", "customer__display_name", "customer__customer_code", "notes"]
    ordering_fields = ["issue_date", "due_date", "total_amount", "balance_due", "created_at"]

    def get_queryset(self):
        qs = BillingDocument.objects.select_related("customer", "created_by", "approved_by").prefetch_related("items", "payments__created_by")
        user = self.request.user
        if not can_view_all_customers(user):
            qs = qs.filter(Q(customer__assigned_to=user) | Q(created_by=user))
        return qs

    def get_permissions(self):
        if self.action in ("approve", "destroy"):
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager", "finance")()]
        if self.action in ("create", "update", "partial_update", "convert_to_invoice"):
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager", "finance", "sales")()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        doc = serializer.save(created_by=self.request.user, updated_by=self.request.user)
        log_audit(
            actor=self.request.user,
            action=f"billing.{doc.doc_type}_created",
            entity_type="BillingDocument",
            entity_id=doc.document_number,
            summary=f"Created {doc.doc_type} {doc.document_number} for {doc.customer.display_name} (₹{doc.total_amount:,.2f})",
            request=self.request,
        )

    def perform_update(self, serializer):
        doc = serializer.save(updated_by=self.request.user)
        log_audit(
            actor=self.request.user,
            action=f"billing.{doc.doc_type}_updated",
            entity_type="BillingDocument",
            entity_id=doc.document_number,
            summary=f"Updated {doc.document_number} (status={doc.status}, total=₹{doc.total_amount:,.2f})",
            request=self.request,
        )

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        doc = self.get_object()
        doc.approved_by = request.user
        doc.approved_at = timezone.now()
        if doc.status == "draft":
            doc.status = "sent" if doc.doc_type == "invoice" else "approved"
        doc.save(update_fields=["approved_by", "approved_at", "status", "updated_at"])
        doc.recalculate_totals(save=True)
        log_audit(
            actor=request.user,
            action="billing.approved",
            entity_type="BillingDocument",
            entity_id=doc.document_number,
            summary=f"Approved {doc.doc_type} {doc.document_number}",
            request=request,
        )
        return Response(BillingDocumentSerializer(doc).data)

    @action(detail=True, methods=["post"], url_path="convert-to-invoice")
    def convert_to_invoice(self, request, pk=None):
        quote = self.get_object()
        if quote.doc_type != "quotation":
            return Response({"detail": "Only quotations can be converted to invoices."}, status=400)
        invoice = BillingDocument.objects.create(
            doc_type="invoice",
            customer=quote.customer,
            reference_doc=quote,
            status="sent",
            issue_date=timezone.localdate(),
            due_date=timezone.localdate() + timedelta(days=30),
            place_of_supply=quote.place_of_supply,
            place_of_supply_code=quote.place_of_supply_code,
            is_gst_applicable=quote.is_gst_applicable,
            discount_amount=quote.discount_amount,
            notes=f"Converted from quotation {quote.document_number}. {quote.notes}".strip(),
            terms=quote.terms,
            created_by=request.user,
            updated_by=request.user,
        )
        for item in quote.items.all():
            BillingLineItem.objects.create(
                document=invoice,
                description=item.description,
                hsn_sac=item.hsn_sac,
                quantity=item.quantity,
                unit_price=item.unit_price,
                tax_rate=item.tax_rate,
            )
        invoice.recalculate_totals(save=True)
        quote.status = "approved"
        quote.save(update_fields=["status", "updated_at"])
        log_audit(
            actor=request.user,
            action="billing.quote_converted",
            entity_type="BillingDocument",
            entity_id=invoice.document_number,
            summary=f"Converted {quote.document_number} -> Invoice {invoice.document_number}",
            request=request,
        )
        return Response(BillingDocumentSerializer(invoice).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        doc = self.get_object()
        pdf_bytes = generate_billing_pdf(doc)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{doc.document_number}.pdf"'
        return response

    @action(detail=False, methods=["get"])
    def summary(self, request):
        user = request.user
        invoices = self.get_queryset().filter(doc_type="invoice").exclude(status="cancelled")
        today = timezone.localdate()
        billed = invoices.aggregate(s=Sum("total_amount"))["s"] or 0
        collected = invoices.aggregate(s=Sum("amount_paid"))["s"] or 0
        outstanding = invoices.aggregate(s=Sum("balance_due"))["s"] or 0
        overdue = invoices.filter(due_date__lt=today, balance_due__gt=0).aggregate(s=Sum("balance_due"))["s"] or 0
        gst_total = invoices.aggregate(s=Sum("tax_total"))["s"] or 0
        can_see_expenses = user.role in ("admin", "manager", "finance", "auditor")
        expenses_total = (Expense.objects.aggregate(s=Sum("amount"))["s"] or 0) if can_see_expenses else 0
        return Response(
            {
                "total_billed": float(billed),
                "total_collected": float(collected),
                "total_outstanding": float(outstanding),
                "total_overdue": float(overdue),
                "total_gst": float(gst_total),
                "total_expenses": float(expenses_total),
                "net_cashflow": (float(collected) - float(expenses_total)) if can_see_expenses else 0.0,
                "invoice_count": invoices.count(),
                "overdue_count": invoices.filter(due_date__lt=today, balance_due__gt=0).count(),
            }
        )


class PaymentViewSet(viewsets.ModelViewSet):
    serializer_class = PaymentSerializer
    filterset_fields = ["invoice", "customer", "method", "payment_date"]
    search_fields = ["receipt_number", "reference_number", "customer__display_name", "invoice__document_number"]

    def get_queryset(self):
        qs = Payment.objects.select_related("invoice", "customer", "created_by").all()
        user = self.request.user
        if not can_view_all_customers(user):
            qs = qs.filter(Q(customer__assigned_to=user) | Q(customer__created_by=user) | Q(created_by=user))
        return qs

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager", "finance")()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        invoice = serializer.validated_data["invoice"]
        payment = serializer.save(
            customer=invoice.customer,
            created_by=self.request.user,
            updated_by=self.request.user,
        )
        log_audit(
            actor=self.request.user,
            action="payment.recorded",
            entity_type="Payment",
            entity_id=payment.receipt_number,
            summary=f"Recorded payment ₹{payment.amount:,.2f} against {invoice.document_number}",
            request=self.request,
        )


class ExpenseViewSet(viewsets.ModelViewSet):
    serializer_class = ExpenseSerializer
    filterset_fields = ["category", "expense_date", "payment_method"]
    search_fields = ["title", "vendor", "reference", "notes"]
    queryset = Expense.objects.select_related("created_by").all()

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [permissions.IsAuthenticated(), HasRole.of("admin", "manager", "finance")()]
        return [permissions.IsAuthenticated(), HasRole.of("admin", "manager", "finance", "auditor")()]

    def perform_create(self, serializer):
        exp = serializer.save(created_by=self.request.user, updated_by=self.request.user)
        log_audit(
            actor=self.request.user,
            action="expense.created",
            entity_type="Expense",
            entity_id=str(exp.id),
            summary=f"Recorded expense '{exp.title}' (₹{exp.amount:,.2f})",
            request=self.request,
        )
