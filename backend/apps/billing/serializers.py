from decimal import Decimal
from django.db import transaction
from rest_framework import serializers
from .models import BillingDocument, BillingLineItem, Expense, Payment


class BillingLineItemSerializer(serializers.ModelSerializer):
    line_subtotal = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = BillingLineItem
        fields = ["id", "description", "hsn_sac", "quantity", "unit_price", "tax_rate", "line_subtotal"]


class PaymentSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.display_name", read_only=True)
    invoice_number = serializers.CharField(source="invoice.document_number", read_only=True)
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            "id", "receipt_number", "invoice", "invoice_number", "customer", "customer_name",
            "amount", "payment_date", "method", "reference_number", "notes",
            "created_by", "created_by_name", "created_at",
        ]
        read_only_fields = ["id", "receipt_number", "customer", "created_by", "created_at"]

    def get_created_by_name(self, obj):
        return obj.created_by.get_full_name() if obj.created_by else "System"

    def validate(self, attrs):
        invoice = attrs.get("invoice")
        amount = attrs.get("amount", Decimal("0"))
        if amount <= 0:
            raise serializers.ValidationError({"amount": "Payment amount must be greater than zero."})
        if invoice and invoice.doc_type != "invoice":
            raise serializers.ValidationError({"invoice": "Payments can only be recorded against invoices."})
        return attrs


class BillingDocumentSerializer(serializers.ModelSerializer):
    items = BillingLineItemSerializer(many=True)
    payments = PaymentSerializer(many=True, read_only=True)
    customer_name = serializers.CharField(source="customer.display_name", read_only=True)
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True)
    customer_gstin = serializers.CharField(source="customer.gstin", read_only=True)
    created_by_name = serializers.SerializerMethodField()
    approved_by_name = serializers.SerializerMethodField()

    class Meta:
        model = BillingDocument
        fields = [
            "id", "document_number", "doc_type", "customer", "customer_name", "customer_code",
            "customer_gstin", "reference_doc", "status", "issue_date", "due_date",
            "place_of_supply", "place_of_supply_code", "is_gst_applicable", "is_interstate",
            "subtotal", "discount_amount", "taxable_amount", "cgst_amount", "sgst_amount",
            "igst_amount", "tax_total", "total_amount", "amount_paid", "balance_due",
            "notes", "terms", "approved_by", "approved_by_name", "approved_at",
            "created_by", "created_by_name", "created_at", "updated_at",
            "items", "payments",
        ]
        read_only_fields = [
            "id", "document_number", "is_interstate", "subtotal", "taxable_amount",
            "cgst_amount", "sgst_amount", "igst_amount", "tax_total",
            "total_amount", "amount_paid", "balance_due", "approved_by", "approved_at",
            "created_by", "created_at", "updated_at",
        ]

    def get_created_by_name(self, obj):
        return obj.created_by.get_full_name() if obj.created_by else "System"

    def get_approved_by_name(self, obj):
        return obj.approved_by.get_full_name() if obj.approved_by else ""

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop("items", [])
        customer = validated_data["customer"]
        validated_data.setdefault("place_of_supply", customer.state or "Karnataka")
        validated_data.setdefault("place_of_supply_code", customer.state_code or "29")
        doc = BillingDocument.objects.create(**validated_data)
        for item in items_data:
            BillingLineItem.objects.create(document=doc, **item)
        doc.recalculate_totals(save=True)
        return doc

    @transaction.atomic
    def update(self, instance, validated_data):
        items_data = validated_data.pop("items", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if items_data is not None:
            instance.items.all().delete()
            for item in items_data:
                BillingLineItem.objects.create(document=instance, **item)
        instance.recalculate_totals(save=True)
        return instance


class ExpenseSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Expense
        fields = [
            "id", "title", "vendor", "category", "amount", "tax_amount",
            "expense_date", "payment_method", "reference", "notes",
            "created_by", "created_by_name", "created_at",
        ]
        read_only_fields = ["id", "created_by", "created_at"]

    def get_created_by_name(self, obj):
        return obj.created_by.get_full_name() if obj.created_by else "System"
