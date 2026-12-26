from rest_framework.permissions import BasePermission


class HasRole(BasePermission):
    allowed_roles: tuple[str, ...] = ()

    @classmethod
    def of(cls, *roles: str):
        return type(
            f"HasRole_{'_'.join(roles)}",
            (cls,),
            {"allowed_roles": roles},
        )

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or not user.is_active:
            return False
        if user.role == "admin":
            return True
        return user.role in self.allowed_roles


class IsWriteAllowedForRole(BasePermission):
    """Read for any authenticated role; write restricted to specified roles."""

    write_roles: tuple[str, ...] = ("admin", "manager")

    @classmethod
    def of(cls, *roles: str):
        return type(
            f"WriteRoles_{'_'.join(roles)}",
            (cls,),
            {"write_roles": roles},
        )

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or not user.is_active:
            return False
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        return user.role == "admin" or user.role in self.write_roles


def can_view_all_customers(user) -> bool:
    return user.role in ("admin", "manager", "finance", "auditor")
