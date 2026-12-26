from decimal import Decimal
import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.core.models import AuditedModel
from apps.customers.models import Customer


class BillingDocument(AuditedModel):
    DOC_TYPES = [
        ("quotation", "Quotation"),
        ("invoice", "Tax Invoice"),
        ("receipt", "Receipt"),
    ]
    STATUSES = [
        ("draft", "Draft"),
        ("sent", "Sent"),
        ("approved", "Approved"),
        ("partially_paid", "Partially Paid"),
        ("paid", "Paid"),
        ("overdue", "Overdue"),
        ("cancelled", "Cancelled"),
    ]

    document_number = models.CharField(max_length=40, unique=True, db_index=True, editable=False)
    doc_type = models.CharField(max_length=20, choices=DOC_TYPES, default="invoice", db_index=True)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="billing_documents")
    reference_doc = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="derived_documents"
    )
    status = models.CharField(max_length=20, choices=STATUSES, default="draft", db_index=True)
    issue_date = models.DateField(default=timezone.localdate, db_index=True)
    due_date = models.DateField(null=True, blank=True, db_index=True)
    place_of_supply = models.CharField(max_length=100, blank=True, default="Tamil Nadu")
    place_of_supply_code = models.CharField(max_length=10, blank=True, default="33")
    is_gst_applicable = models.BooleanField(default=True)
    is_interstate = models.BooleanField(default=False)

    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    taxable_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    cgst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    sgst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    igst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    tax_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    amount_paid = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    balance_due = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))

    notes = models.TextField(blank=True, default="")
    terms = models.TextField(
        blank=True,
        default="Payment due within 30 days. Interest @ 1.5% per month applies on overdue balances.",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_billing_docs",
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-issue_date", "-created_at"]

    def _generate_number(self) -> str:
        prefix = {"quotation": "QT", "invoice": "INV", "receipt": "RCP"}.get(self.doc_type, "DOC")
        year = (self.issue_date or timezone.localdate()).strftime("%y%m")
        base_prefix = f"{prefix}-{year}-"
        last = (
            BillingDocument.objects.filter(document_number__startswith=base_prefix)
            .order_by("-document_number")
            .values_list("document_number", flat=True)
            .first()
        )
        seq = int(last.split("-")[-1]) + 1 if last else 1
        return f"{base_prefix}{seq:04d}"

    def recalculate_totals(self, save: bool = True):
        items = list(self.items.all())
        subtotal = sum((i.line_subtotal for i in items), Decimal("0.00"))
        discount = min(self.discount_amount or Decimal("0.00"), subtotal)
        taxable = (subtotal - discount).quantize(Decimal("0.01"))

        company_code = (settings.COMPANY_STATE_CODE or "29").strip()
        cust_code = (self.place_of_supply_code or self.customer.state_code or company_code).strip()
        self.is_interstate = company_code != cust_code

        cgst = Decimal("0.00")
        sgst = Decimal("0.00")
        igst = Decimal("0.00")
        if self.is_gst_applicable and subtotal > 0:
            ratio = taxable / subtotal
            for item in items:
                eff_taxable = (item.line_subtotal * ratio).quantize(Decimal("0.01"))
                tax = (eff_taxable * item.tax_rate / Decimal("100")).quantize(Decimal("0.01"))
                if self.is_interstate:
                    igst += tax
                else:
                    half = (tax / Decimal("2")).quantize(Decimal("0.01"))
                    cgst += half
                    sgst += tax - half

        tax_total = (cgst + sgst + igst).quantize(Decimal("0.01"))
        total = (taxable + tax_total).quantize(Decimal("0.01"))
        paid = sum((p.amount for p in self.payments.all()), Decimal("0.00"))
        if self.doc_type == "receipt" and paid == 0:
            paid = total
        balance = max(total - paid, Decimal("0.00"))

        self.subtotal = subtotal.quantize(Decimal("0.01"))
        self.discount_amount = discount.quantize(Decimal("0.01"))
        self.taxable_amount = taxable
        self.cgst_amount = cgst
        self.sgst_amount = sgst
        self.igst_amount = igst
        self.tax_total = tax_total
        self.total_amount = total
        self.amount_paid = paid.quantize(Decimal("0.01"))
        self.balance_due = balance.quantize(Decimal("0.01"))

        if self.doc_type == "invoice" and self.status not in ("draft", "cancelled"):
            if balance == 0 and total > 0:
                self.status = "paid"
            elif paid > 0:
                self.status = "partially_paid"
            elif self.due_date and self.due_date < timezone.localdate():
                self.status = "overdue"

        if save:
            super().save(
                update_fields=[
                    "is_interstate", "subtotal", "discount_amount", "taxable_amount",
                    "cgst_amount", "sgst_amount", "igst_amount", "tax_total",
                    "total_amount", "amount_paid", "balance_due", "status", "updated_at",
                ]
            )

    def save(self, *args, **kwargs):
        if not self.document_number:
            self.document_number = self._generate_number()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.document_number} ({self.customer.display_name})"


class BillingLineItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(BillingDocument, on_delete=models.CASCADE, related_name="items")
    description = models.CharField(max_length=255)
    hsn_sac = models.CharField(max_length=20, blank=True, default="998314")
    quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("1.00"))
    unit_price = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("18.00"))

    @property
    def line_subtotal(self) -> Decimal:
        return (self.quantity * self.unit_price).quantize(Decimal("0.01"))


class Payment(AuditedModel):
    METHODS = [
        ("bank_transfer", "Bank Transfer / NEFT / RTGS"),
        ("upi", "UPI"),
        ("card", "Credit / Debit Card"),
        ("cheque", "Cheque"),
        ("cash", "Cash"),
    ]

    receipt_number = models.CharField(max_length=40, unique=True, editable=False)
    invoice = models.ForeignKey(BillingDocument, on_delete=models.PROTECT, related_name="payments")
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    payment_date = models.DateField(default=timezone.localdate, db_index=True)
    method = models.CharField(max_length=25, choices=METHODS, default="bank_transfer")
    reference_number = models.CharField(max_length=120, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-payment_date", "-created_at"]

    def save(self, *args, **kwargs):
        if not self.receipt_number:
            yr = (self.payment_date or timezone.localdate()).strftime("%y%m")
            count = Payment.objects.filter(receipt_number__startswith=f"PAY-{yr}-").count() + 1
            self.receipt_number = f"PAY-{yr}-{count:04d}"
        super().save(*args, **kwargs)
        self.invoice.recalculate_totals(save=True)


class Expense(AuditedModel):
    CATEGORIES = [
        ("payroll", "Payroll & Contractors"),
        ("software", "Cloud & Software"),
        ("marketing", "Marketing & Sales"),
        ("office", "Office & Operations"),
        ("travel", "Travel & Client Visits"),
        ("tax", "Taxes & Compliance"),
        ("other", "Other"),
    ]

    title = models.CharField(max_length=200)
    vendor = models.CharField(max_length=180, blank=True, default="")
    category = models.CharField(max_length=30, choices=CATEGORIES, default="other", db_index=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    expense_date = models.DateField(default=timezone.localdate, db_index=True)
    payment_method = models.CharField(max_length=30, default="bank_transfer")
    reference = models.CharField(max_length=120, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-expense_date", "-created_at"]
