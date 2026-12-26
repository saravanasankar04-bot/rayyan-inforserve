from django.conf import settings
from django.db import models
from apps.core.models import AuditedModel
from apps.core.security import decrypt_value, encrypt_value


class Customer(AuditedModel):
    CUSTOMER_TYPES = [
        ("home", "Home"),
        ("smb", "SMB"),
        ("corporate", "Corporate"),
        ("shop", "Shop"),
    ]
    SERVICE_TYPES = [
        ("amc", "AMC"),
        ("on_call", "On-Call"),
        ("product", "Product"),
    ]
    STATUS_CHOICES = [
        ("lead", "Lead"),
        ("active", "Active"),
        ("at_risk", "At Risk"),
        ("inactive", "Inactive"),
        ("churned", "Churned"),
    ]
    CATEGORY_CHOICES = [
        ("enterprise", "Enterprise"),
        ("mid_market", "Mid-Market"),
        ("smb", "SMB"),
        ("vip", "VIP"),
        ("government", "Government"),
    ]

    customer_code = models.CharField(max_length=24, unique=True, db_index=True, editable=False)
    customer_type = models.CharField(max_length=20, choices=CUSTOMER_TYPES, default="home", db_index=True)
    service_type = models.CharField(max_length=20, choices=SERVICE_TYPES, default="amc", db_index=True)
    display_name = models.CharField(max_length=200, db_index=True)
    company_name = models.CharField(max_length=200, blank=True, default="")
    primary_contact_name = models.CharField(max_length=150, blank=True, default="")
    email = models.EmailField(blank=True, default="", db_index=True)
    phone = models.CharField(max_length=30, blank=True, default="", db_index=True)
    alternate_phone = models.CharField(max_length=30, blank=True, default="")
    website = models.CharField(max_length=255, blank=True, default="")

    # Compliance & Encrypted sensitive identifiers
    gstin = models.CharField(max_length=32, blank=True, default="", db_index=True)
    pan_encrypted = models.CharField(max_length=255, blank=True, default="")

    # Address
    billing_address = models.TextField(blank=True, default="")
    shipping_address = models.TextField(blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="", db_index=True)
    state = models.CharField(max_length=100, blank=True, default="Tamil Nadu")
    state_code = models.CharField(max_length=10, blank=True, default="33")
    postal_code = models.CharField(max_length=20, blank=True, default="")
    country = models.CharField(max_length=80, default="India")

    # CRM Classification
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active", db_index=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="mid_market", db_index=True)
    industry = models.CharField(max_length=120, blank=True, default="")
    source = models.CharField(max_length=80, blank=True, default="Direct")
    tags = models.JSONField(default=list, blank=True)
    requirements = models.TextField(blank=True, default="")
    notes = models.TextField(blank=True, default="")

    credit_limit = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_customers",
    )

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.customer_code:
            existing = Customer.objects.order_by("-customer_code").values_list("customer_code", flat=True).first()
            if existing and existing.startswith("CUS-"):
                try:
                    num = int(existing.split("-")[1]) + 1
                except ValueError:
                    num = Customer.objects.count() + 1001
            else:
                num = 1001
            self.customer_code = f"CUS-{num:04d}"
        super().save(*args, **kwargs)

    @property
    def pan(self) -> str:
        return decrypt_value(self.pan_encrypted)

    def set_pan(self, raw_pan: str):
        self.pan_encrypted = encrypt_value((raw_pan or "").strip().upper())

    def __str__(self):
        return f"{self.customer_code} — {self.display_name}"


class CustomerContact(AuditedModel):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="contacts")
    name = models.CharField(max_length=150)
    designation = models.CharField(max_length=120, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=30, blank=True, default="")
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_primary", "name"]


class CustomerInteraction(AuditedModel):
    TYPES = [
        ("call", "Phone Call"),
        ("email", "Email"),
        ("meeting", "Meeting"),
        ("whatsapp", "WhatsApp / Chat"),
        ("service", "Service Visit"),
        ("note", "Internal Note"),
    ]

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="interactions")
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="logged_interactions",
    )
    interaction_type = models.CharField(max_length=20, choices=TYPES, default="call")
    subject = models.CharField(max_length=200)
    summary = models.TextField()
    outcome = models.CharField(max_length=160, blank=True, default="")
    occurred_at = models.DateTimeField()

    class Meta:
        ordering = ["-occurred_at"]


class CustomerComplaint(AuditedModel):
    PRIORITIES = [("low", "Low"), ("medium", "Medium"), ("high", "High"), ("critical", "Critical")]
    STATUSES = [
        ("open", "Open"),
        ("investigating", "Investigating"),
        ("resolved", "Resolved"),
        ("closed", "Closed"),
    ]

    ticket_code = models.CharField(max_length=24, unique=True, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="complaints")
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_complaints"
    )
    subject = models.CharField(max_length=200)
    description = models.TextField()
    priority = models.CharField(max_length=20, choices=PRIORITIES, default="medium")
    status = models.CharField(max_length=20, choices=STATUSES, default="open", db_index=True)
    resolution_notes = models.TextField(blank=True, default="")
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.ticket_code:
            count = CustomerComplaint.objects.count() + 1
            self.ticket_code = f"CMP-{count:04d}"
        super().save(*args, **kwargs)
