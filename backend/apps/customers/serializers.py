from rest_framework import serializers
from .models import Customer, CustomerComplaint, CustomerContact, CustomerInteraction


class CustomerContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerContact
        fields = ["id", "customer", "name", "designation", "email", "phone", "is_primary", "created_at"]


class CustomerInteractionSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    customer_name = serializers.CharField(source="customer.display_name", read_only=True)

    class Meta:
        model = CustomerInteraction
        fields = [
            "id", "customer", "customer_name", "employee", "employee_name",
            "interaction_type", "subject", "summary", "outcome", "occurred_at", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def get_employee_name(self, obj):
        return obj.employee.get_full_name() if obj.employee else "System"


class CustomerComplaintSerializer(serializers.ModelSerializer):
    assigned_to_name = serializers.SerializerMethodField()
    customer_name = serializers.CharField(source="customer.display_name", read_only=True)

    class Meta:
        model = CustomerComplaint
        fields = [
            "id", "ticket_code", "customer", "customer_name", "assigned_to", "assigned_to_name",
            "subject", "description", "priority", "status", "resolution_notes",
            "resolved_at", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "ticket_code", "created_at", "updated_at"]

    def get_assigned_to_name(self, obj):
        return obj.assigned_to.get_full_name() if obj.assigned_to else "Unassigned"


class CustomerSerializer(serializers.ModelSerializer):
    assigned_to_name = serializers.SerializerMethodField()
    pan = serializers.CharField(write_only=True, required=False, allow_blank=True)
    pan_masked = serializers.SerializerMethodField()
    total_billed = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True, default=0)
    total_outstanding = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True, default=0)
    document_count = serializers.IntegerField(read_only=True, default=0)
    open_complaints = serializers.IntegerField(read_only=True, default=0)
    created_by_name = serializers.SerializerMethodField()
    updated_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = [
            "id", "customer_code", "customer_type", "service_type", "display_name", "company_name",
            "primary_contact_name", "email", "phone", "alternate_phone", "website",
            "gstin", "pan", "pan_masked", "billing_address", "shipping_address",
            "city", "state", "state_code", "postal_code", "country",
            "status", "category", "industry", "source", "tags", "requirements", "notes",
            "credit_limit", "assigned_to", "assigned_to_name",
            "total_billed", "total_outstanding", "document_count", "open_complaints",
            "created_by", "created_by_name", "updated_by", "updated_by_name",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "customer_code", "created_by", "updated_by", "created_at", "updated_at"]

    def get_assigned_to_name(self, obj):
        return obj.assigned_to.get_full_name() if obj.assigned_to else "Unassigned"

    def get_pan_masked(self, obj):
        raw = obj.pan
        if not raw:
            return ""
        if len(raw) >= 4:
            return "•" * (len(raw) - 4) + raw[-4:]
        return "••••"

    def get_created_by_name(self, obj):
        return obj.created_by.get_full_name() if obj.created_by else "System"

    def get_updated_by_name(self, obj):
        return obj.updated_by.get_full_name() if obj.updated_by else "System"

    def create(self, validated_data):
        pan = validated_data.pop("pan", "")
        customer = Customer(**validated_data)
        if pan:
            customer.set_pan(pan)
        customer.save()
        return customer

    def update(self, instance, validated_data):
        pan = validated_data.pop("pan", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if pan is not None:
            instance.set_pan(pan)
        instance.save()
        return instance
