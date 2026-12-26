from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    ActiveSessionListView,
    ChangePasswordView,
    DepartmentViewSet,
    EmployeeViewSet,
    LoginView,
    LogoutView,
    MFADisableView,
    MFASetupView,
    MFAVerifyEnableView,
    MeView,
    RevokeSessionView,
    SecurityEventListView,
)

router = DefaultRouter()
router.register("departments", DepartmentViewSet, basename="departments")
router.register("employees", EmployeeViewSet, basename="employees")

urlpatterns = [
    path("login/", LoginView.as_view(), name="auth-login"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("change-password/", ChangePasswordView.as_view(), name="auth-change-password"),
    path("mfa/setup/", MFASetupView.as_view(), name="mfa-setup"),
    path("mfa/enable/", MFAVerifyEnableView.as_view(), name="mfa-enable"),
    path("mfa/disable/", MFADisableView.as_view(), name="mfa-disable"),
    path("sessions/", ActiveSessionListView.as_view(), name="auth-sessions"),
    path("sessions/<uuid:pk>/revoke/", RevokeSessionView.as_view(), name="auth-session-revoke"),
    path("security-events/", SecurityEventListView.as_view(), name="security-events"),
    path("", include(router.urls)),
]
