import base64
import io
from datetime import timedelta

import pyotp
import qrcode
from django.conf import settings
from django.contrib.auth import authenticate
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit.services import log_audit
from apps.core.security import decrypt_value, encrypt_value, get_client_ip
from .models import ActiveSession, Department, ROLE_PERMISSIONS_MATRIX, SecurityEvent, User
from .permissions import HasRole
from .serializers import (
    ActiveSessionSerializer,
    DepartmentSerializer,
    EmployeeCreateSerializer,
    SecurityEventSerializer,
    UserSerializer,
)


def _device_from_ua(ua: str) -> str:
    ua_l = (ua or "").lower()
    browser = "Browser"
    if "edg" in ua_l:
        browser = "Edge"
    elif "chrome" in ua_l:
        browser = "Chrome"
    elif "firefox" in ua_l:
        browser = "Firefox"
    elif "safari" in ua_l:
        browser = "Safari"
    os_name = "Unknown OS"
    if "windows" in ua_l:
        os_name = "Windows"
    elif "mac" in ua_l:
        os_name = "macOS"
    elif "linux" in ua_l:
        os_name = "Linux"
    elif "android" in ua_l:
        os_name = "Android"
    elif "iphone" in ua_l or "ios" in ua_l:
        os_name = "iOS"
    return f"{browser} on {os_name}"


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""
        otp_code = (request.data.get("otp_code") or "").strip()
        ip = get_client_ip(request)
        ua = request.META.get("HTTP_USER_AGENT", "")[:300]

        user_obj = User.objects.filter(email=email).first()
        if user_obj and user_obj.locked_until and user_obj.locked_until > timezone.now():
            SecurityEvent.objects.create(
                user=user_obj, email_attempted=email, event_type="account_locked",
                ip_address=ip, user_agent=ua, details="Login blocked while account is temporarily locked.",
            )
            return Response(
                {"detail": "Account temporarily locked due to repeated failed attempts. Try again later."},
                status=status.HTTP_423_LOCKED,
            )

        user = authenticate(request, username=email, password=password)
        if not user or not user.is_active:
            if user_obj:
                user_obj.failed_login_attempts += 1
                if user_obj.failed_login_attempts >= 5:
                    user_obj.locked_until = timezone.now() + timedelta(minutes=15)
                user_obj.save(update_fields=["failed_login_attempts", "locked_until"])
            SecurityEvent.objects.create(
                user=user_obj, email_attempted=email, event_type="login_failed",
                ip_address=ip, user_agent=ua, details="Invalid credentials.",
            )
            return Response({"detail": "Invalid email or password."}, status=status.HTTP_401_UNAUTHORIZED)

        if user.mfa_enabled:
            if not otp_code:
                SecurityEvent.objects.create(
                    user=user, email_attempted=email, event_type="mfa_challenge",
                    ip_address=ip, user_agent=ua, details="Awaiting TOTP verification.",
                )
                return Response({"mfa_required": True, "detail": "Enter your 6-digit authenticator code."}, status=200)
            secret = decrypt_value(user.mfa_secret)
            totp = pyotp.TOTP(secret)
            if not totp.verify(otp_code, valid_window=1):
                SecurityEvent.objects.create(
                    user=user, email_attempted=email, event_type="login_failed",
                    ip_address=ip, user_agent=ua, details="Invalid MFA code.",
                )
                return Response({"detail": "Invalid MFA verification code."}, status=status.HTTP_401_UNAUTHORIZED)

        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login = timezone.now()
        user.last_login_ip = ip
        user.save(update_fields=["failed_login_attempts", "locked_until", "last_login", "last_login_ip"])

        refresh = RefreshToken.for_user(user)
        ActiveSession.objects.create(
            user=user,
            jti=str(refresh["jti"]),
            ip_address=ip,
            user_agent=ua,
            device_label=_device_from_ua(ua),
        )
        SecurityEvent.objects.create(
            user=user, email_attempted=email, event_type="login_success",
            ip_address=ip, user_agent=ua, details="Signed in successfully.",
        )
        log_audit(
            actor=user, action="auth.login", entity_type="User",
            entity_id=user.id, summary=f"{user.email} signed in from {ip or 'local'}", request=request,
        )
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserSerializer(user).data,
            }
        )


class LogoutView(APIView):
    def post(self, request):
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                jti = str(token.get("jti", ""))
                ActiveSession.objects.filter(jti=jti, user=request.user).update(revoked=True)
                token.blacklist()
            except Exception:
                pass
        log_audit(
            actor=request.user, action="auth.logout", entity_type="User",
            entity_id=request.user.id, summary=f"{request.user.email} signed out", request=request,
        )
        return Response({"detail": "Signed out successfully."})


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        allowed = {"first_name", "last_name", "phone"}
        data = {k: v for k, v in request.data.items() if k in allowed}
        for k, v in data.items():
            setattr(request.user, k, v)
        request.user.save(update_fields=list(data.keys()) if data else None)
        return Response(UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    def post(self, request):
        old_pw = request.data.get("old_password") or ""
        new_pw = request.data.get("new_password") or ""
        if not request.user.check_password(old_pw):
            return Response({"detail": "Current password is incorrect."}, status=400)
        if len(new_pw) < 8:
            return Response({"detail": "New password must be at least 8 characters."}, status=400)
        request.user.set_password(new_pw)
        request.user.save(update_fields=["password"])
        SecurityEvent.objects.create(
            user=request.user, email_attempted=request.user.email, event_type="password_changed",
            ip_address=get_client_ip(request), details="User changed account password.",
        )
        log_audit(
            actor=request.user, action="auth.password_changed", entity_type="User",
            entity_id=request.user.id, summary="Password updated", request=request,
        )
        return Response({"detail": "Password changed successfully."})


class MFASetupView(APIView):
    def post(self, request):
        secret = pyotp.random_base32()
        request.user.mfa_secret = encrypt_value(secret)
        request.user.save(update_fields=["mfa_secret"])
        uri = pyotp.TOTP(secret).provisioning_uri(
            name=request.user.email, issuer_name=settings.BRAND_NAME
        )
        img = qrcode.make(uri)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        qr_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return Response(
            {
                "secret": secret,
                "otpauth_uri": uri,
                "qr_code_data_url": f"data:image/png;base64,{qr_b64}",
            }
        )


class MFAVerifyEnableView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "mfa"
    def post(self, request):
        code = (request.data.get("code") or "").strip()
        secret = decrypt_value(request.user.mfa_secret)
        if not secret:
            return Response({"detail": "Run MFA setup first."}, status=400)
        if not pyotp.TOTP(secret).verify(code, valid_window=1):
            return Response({"detail": "Invalid verification code."}, status=400)
        request.user.mfa_enabled = True
        request.user.save(update_fields=["mfa_enabled"])
        SecurityEvent.objects.create(
            user=request.user, email_attempted=request.user.email, event_type="mfa_enabled",
            ip_address=get_client_ip(request), details="TOTP MFA enabled.",
        )
        log_audit(
            actor=request.user, action="security.mfa_enabled", entity_type="User",
            entity_id=request.user.id, summary="Enabled TOTP MFA", request=request,
        )
        return Response({"mfa_enabled": True, "detail": "MFA enabled successfully."})


class MFADisableView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "mfa"
    def post(self, request):
        password = request.data.get("password") or ""
        if not request.user.check_password(password):
            return Response({"detail": "Password confirmation failed."}, status=400)
        request.user.mfa_enabled = False
        request.user.mfa_secret = ""
        request.user.save(update_fields=["mfa_enabled", "mfa_secret"])
        SecurityEvent.objects.create(
            user=request.user, email_attempted=request.user.email, event_type="mfa_disabled",
            ip_address=get_client_ip(request), details="TOTP MFA disabled.",
        )
        log_audit(
            actor=request.user, action="security.mfa_disabled", entity_type="User",
            entity_id=request.user.id, summary="Disabled TOTP MFA", request=request, severity="warning",
        )
        return Response({"mfa_enabled": False, "detail": "MFA disabled."})


class DepartmentViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentSerializer
    queryset = Department.objects.annotate(employee_count=Count("employees"))

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.IsAuthenticated()]
        return [permissions.IsAuthenticated(), HasRole.of("admin")()]


class EmployeeViewSet(viewsets.ModelViewSet):
    queryset = User.objects.select_related("department").all()
    filterset_fields = ["role", "department", "is_active"]
    search_fields = ["first_name", "last_name", "email", "employee_code", "job_title"]
    ordering_fields = ["employee_code", "first_name", "date_joined", "role"]

    def get_serializer_class(self):
        if self.action == "create":
            return EmployeeCreateSerializer
        return UserSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve", "workload", "role_matrix"):
            return [permissions.IsAuthenticated()]
        return [permissions.IsAuthenticated(), HasRole.of("admin", "manager")()]

    def perform_create(self, serializer):
        emp = serializer.save()
        log_audit(
            actor=self.request.user, action="employee.created", entity_type="User",
            entity_id=emp.id, summary=f"Created employee {emp.get_full_name()} ({emp.role})",
            request=self.request,
        )

    def perform_update(self, serializer):
        emp = serializer.save()
        log_audit(
            actor=self.request.user, action="employee.updated", entity_type="User",
            entity_id=emp.id, summary=f"Updated employee {emp.get_full_name()} ({emp.role})",
            request=self.request,
        )

    @action(detail=False, methods=["get"])
    def role_matrix(self, request):
        return Response(ROLE_PERMISSIONS_MATRIX)

    @action(detail=False, methods=["get"])
    def workload(self, request):
        now = timezone.now()
        users = User.objects.select_related("department").annotate(
            assigned_customers=Count("assigned_customers", distinct=True),
            active_tasks=Count(
                "assigned_tasks",
                filter=Q(assigned_tasks__status__in=["pending", "in_progress"]),
                distinct=True,
            ),
            overdue_tasks=Count(
                "assigned_tasks",
                filter=Q(assigned_tasks__status__in=["pending", "in_progress"], assigned_tasks__due_at__lt=now),
                distinct=True,
            ),
            completed_tasks=Count(
                "assigned_tasks",
                filter=Q(assigned_tasks__status="completed"),
                distinct=True,
            ),
            interactions_logged=Count("logged_interactions", distinct=True),
        )
        data = []
        for u in users:
            total_tasks = u.active_tasks + u.completed_tasks
            completion_rate = round((u.completed_tasks / total_tasks) * 100, 1) if total_tasks else 0.0
            data.append(
                {
                    "id": str(u.id),
                    "employee_code": u.employee_code,
                    "full_name": u.get_full_name(),
                    "email": u.email,
                    "role": u.role,
                    "job_title": u.job_title,
                    "department_name": u.department.name if u.department else "",
                    "is_active": u.is_active,
                    "mfa_enabled": u.mfa_enabled,
                    "assigned_customers": u.assigned_customers,
                    "active_tasks": u.active_tasks,
                    "overdue_tasks": u.overdue_tasks,
                    "completed_tasks": u.completed_tasks,
                    "interactions_logged": u.interactions_logged,
                    "completion_rate": completion_rate,
                }
            )
        return Response(data)


class ActiveSessionListView(generics.ListAPIView):
    serializer_class = ActiveSessionSerializer

    def get_queryset(self):
        if self.request.user.role in ("admin", "auditor"):
            return ActiveSession.objects.select_related("user").all()
        return ActiveSession.objects.filter(user=self.request.user)


class RevokeSessionView(APIView):
    def post(self, request, pk):
        qs = ActiveSession.objects.all()
        if request.user.role != "admin":
            qs = qs.filter(user=request.user)
        session = qs.filter(pk=pk).first()
        if not session:
            return Response({"detail": "Session not found."}, status=404)
        session.revoked = True
        session.save(update_fields=["revoked"])
        SecurityEvent.objects.create(
            user=session.user, email_attempted=session.user.email, event_type="session_revoked",
            ip_address=get_client_ip(request), details=f"Session revoked by {request.user.email}.",
        )
        log_audit(
            actor=request.user, action="security.session_revoked", entity_type="ActiveSession",
            entity_id=session.id, summary=f"Revoked session for {session.user.email}", request=request, severity="warning",
        )
        return Response({"detail": "Session revoked."})


class SecurityEventListView(generics.ListAPIView):
    serializer_class = SecurityEventSerializer
    permission_classes = [permissions.IsAuthenticated, HasRole.of("admin", "manager", "auditor")]
    filterset_fields = ["event_type", "email_attempted"]
    queryset = SecurityEvent.objects.select_related("user").all()
