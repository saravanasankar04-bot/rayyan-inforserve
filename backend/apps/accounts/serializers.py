from rest_framework import serializers
from .models import ActiveSession, Department, SecurityEvent, User


class DepartmentSerializer(serializers.ModelSerializer):
    employee_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Department
        fields = ["id", "name", "code", "description", "employee_count", "created_at"]


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    department_name = serializers.CharField(source="department.name", read_only=True, default="")
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "employee_code",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "job_title",
            "role",
            "department",
            "department_name",
            "is_active",
            "mfa_enabled",
            "date_joined",
            "last_login",
            "last_login_ip",
            "permissions",
        ]
        read_only_fields = ["id", "employee_code", "date_joined", "last_login", "last_login_ip", "mfa_enabled"]

    def get_full_name(self, obj):
        return obj.get_full_name()

    def get_permissions(self, obj):
        return obj.get_permissions()


class EmployeeCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = [
            "email",
            "password",
            "first_name",
            "last_name",
            "phone",
            "job_title",
            "role",
            "department",
            "is_active",
        ]

    def create(self, validated_data):
        password = validated_data.pop("password")
        return User.objects.create_user(password=password, **validated_data)


class ActiveSessionSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True)
    user_name = serializers.SerializerMethodField()

    class Meta:
        model = ActiveSession
        fields = [
            "id", "user", "user_email", "user_name", "ip_address",
            "user_agent", "device_label", "created_at", "last_seen_at", "revoked",
        ]

    def get_user_name(self, obj):
        return obj.user.get_full_name()


class SecurityEventSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()

    class Meta:
        model = SecurityEvent
        fields = [
            "id", "user", "user_name", "email_attempted", "event_type",
            "ip_address", "user_agent", "details", "created_at",
        ]

    def get_user_name(self, obj):
        return obj.user.get_full_name() if obj.user else obj.email_attempted or "Unknown"
