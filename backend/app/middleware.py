"""Custom role-based access control (RBAC) middleware.

Rules enforced here:
- Unauthenticated users on protected HTML routes are redirected to login.
- Wrong role on HTML route -> HTTP 403.
- Wrong role on JSON API route -> JSON 403 (never an HTML redirect).
- Public prefixes (catalog, auth, admin) always pass through.
"""

import json

from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect
from django.urls import reverse


def get_user_role(user):
    """Return ``"vendor"``, ``"customer"``, ``"superuser"`` or ``None``."""
    if not getattr(user, "is_authenticated", False):
        return None
    if getattr(user, "is_superuser", False):
        return "superuser"
    try:
        return user.profile.role
    except Exception:
        return "customer"


class RoleBasedAccessControlMiddleware:
    EXEMPT_PREFIXES = (
        "/admin/",
        "/accounts/",
        "/api/auth/",
        "/api/catalog/",
        "/catalog/",
    )

    ROLE_RULES = {
        "/vendor/": "vendor",
        "/api/vendor/": "vendor",
        "/customer/": "customer",
        "/api/cart/": "customer",
        "/api/customer/": "customer",
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info

        if path == "/" or any(path.startswith(p) for p in self.EXEMPT_PREFIXES):
            return self.get_response(request)

        if not request.user.is_authenticated:
            if path.startswith("/api/"):
                return self._json_error("Authentication required.", 401)
            login_url = reverse("login")
            return redirect(f"{login_url}?next={path}")

        role = get_user_role(request.user)
        if role == "superuser":
            return self.get_response(request)

        required_role = None
        for prefix, required in self.ROLE_RULES.items():
            if path.startswith(prefix):
                required_role = required
                break

        if required_role and role != required_role:
            if path.startswith("/api/"):
                return self._json_error(
                    "You do not have permission to access this resource.", 403
                )
            return HttpResponseForbidden(
                "You do not have permission to access this page."
            )

        return self.get_response(request)

    @staticmethod
    def _json_error(message: str, status: int) -> JsonResponse:
        return JsonResponse(
            {"error": {"message": message, "code": status}},
            status=status,
        )
