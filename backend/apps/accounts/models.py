import uuid
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


ROLE_CHOICES = [
    ("admin", "Administrator"),
    ("manager", "Manager"),
    ("sales", "Sales Executive"),
    ("finance", "Finance Officer"),
    ("support", "Support Specialist"),
    ("auditor", "Auditor (Read-Only)"),
]

ROLE_PERMISSIONS_MATRIX = {
    "admin": ["*"],
    "manager": [
        "customers.read", "customers.write", "customers.assign",
        "documents.read", "documents.write",
        "billing.read", "billing.write", "billing.approve",
        "tasks.read", "tasks.write",
        "employees.read", "analytics.read", "analytics.export",
        "ai.read", "ai.run", "ai.approve", "audit.read",
    ],
    "sales": [
        "customers.read_assigned", "customers.write_assigned",
        "documents.read_assigned", "documents.write_assigned",
        "billing.read_assigned", "billing.write_quotation",
        "tasks.read", "tasks.write", "analytics.read_basic",
    ],
    "finance": [
        "customers.read",
        "documents.read", "documents.write",
        "billing.read", "billing.write", "billing.approve",
        "tasks.read", "tasks.write", "analytics.read", "analytics.export",
        "ai.read",
    ],
    "support": [
        "customers.read_assigned", "customers.write_interaction",
        "documents.read_assigned", "documents.write_assigned",
        "tasks.read", "tasks.write",
    ],
    "auditor": [
        "customers.read", "documents.read", "billing.read",
        "tasks.read", "employees.read", "analytics.read",
        "ai.read", "audit.read",
    ],
}


class Department(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email address is required.")
        email = self.normalize_email(email).lower()
        if not extra_fields.get("employee_code"):
            count = self.model.objects.count() + 1
            extra_fields["employee_code"] = f"EMP-{count:04d}"
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", "admin")
        extra_fields.setdefault("first_name", "System")
        extra_fields.setdefault("last_name", "Admin")
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee_code = models.CharField(max_length=20, unique=True, db_index=True)
    email = models.EmailField(unique=True, db_index=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100, blank=True, default="")
    phone = models.CharField(max_length=30, blank=True, default="")
    job_title = models.CharField(max_length=120, blank=True, default="")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="sales", db_index=True)
    department = models.ForeignKey(
        Department, null=True, blank=True, on_delete=models.SET_NULL, related_name="employees"
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(auto_now_add=True)

    # Multi-Factor Authentication (TOTP)
    mfa_enabled = models.BooleanField(default=False)
    mfa_secret = models.CharField(max_length=255, blank=True, default="")

    # Security tracking
    failed_login_attempts = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    last_login_ip = models.CharField(max_length=64, blank=True, default="")

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name"]

    class Meta:
        ordering = ["employee_code"]

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip() or self.email

    def has_perm_code(self, code: str) -> bool:
        perms = ROLE_PERMISSIONS_MATRIX.get(self.role, [])
        return "*" in perms or code in perms

    def get_permissions(self) -> list[str]:
        return ROLE_PERMISSIONS_MATRIX.get(self.role, [])

    def __str__(self):
        return f"{self.get_full_name()} ({self.employee_code})"


class ActiveSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="active_sessions")
    jti = models.CharField(max_length=255, unique=True, db_index=True)
    ip_address = models.CharField(max_length=64, blank=True, default="")
    user_agent = models.CharField(max_length=300, blank=True, default="")
    device_label = models.CharField(max_length=120, blank=True, default="Web Browser")
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)
    revoked = models.BooleanField(default=False)

    class Meta:
        ordering = ["-last_seen_at"]


class SecurityEvent(models.Model):
    EVENT_TYPES = [
        ("login_success", "Login Success"),
        ("login_failed", "Login Failed"),
        ("mfa_challenge", "MFA Challenge"),
        ("mfa_enabled", "MFA Enabled"),
        ("mfa_disabled", "MFA Disabled"),
        ("session_revoked", "Session Revoked"),
        ("account_locked", "Account Locked"),
        ("password_changed", "Password Changed"),
        ("unauthorized_access", "Unauthorized Access Attempt"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="security_events")
    email_attempted = models.CharField(max_length=255, blank=True, default="")
    event_type = models.CharField(max_length=40, choices=EVENT_TYPES, db_index=True)
    ip_address = models.CharField(max_length=64, blank=True, default="")
    user_agent = models.CharField(max_length=300, blank=True, default="")
    details = models.CharField(max_length=500, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
