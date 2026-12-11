"""Custom security middlewares for Barteran:

1. ``RoleBasedAccessControlMiddleware`` - enforces role-based route access.
2. ``ApiRateLimitMiddleware`` - enforces per-user / per-IP request rate limits.
3. ``SecurityAuditMiddleware`` - records sensitive admin/vendor actions and
   security events (401/403/429) into ``app.models.AuditLog``.
"""

import ipaddress
import logging
import time

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect
from django.urls import reverse

from app.models import AuditLog

logger = logging.getLogger("app.security")

_UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def sanitize_log_text(value: str, max_len: int = 255) -> str:
    """Strip control characters to prevent log injection and bound length."""
    if not value:
        return ""
    cleaned = "".join(" " if ord(ch) < 32 or ord(ch) == 127 else ch for ch in str(value))
    return cleaned.strip()[:max_len]


def _parse_valid_ip(raw: str):
    candidate = (raw or "").strip()
    if not candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def get_client_ip(request):
    """Return validated client IP.

    Ignores ``X-Forwarded-For`` unless ``TRUST_PROXY_HEADERS`` is explicitly
    enabled in settings, preventing IP-spoofing bypasses of rate limits.
    """
    if request is None:
        return None
    if getattr(settings, "TRUST_PROXY_HEADERS", False):
        xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if xff:
            parsed = _parse_valid_ip(xff.split(",")[0])
            if parsed:
                return parsed
    return _parse_valid_ip(request.META.get("REMOTE_ADDR", ""))


def record_audit_event(
    *,
    action: str,
    method: str,
    path: str,
    status_code: int,
    actor=None,
    actor_username: str = "",
    ip_address=None,
    user_agent: str = "",
    details: str = "",
):
    """Persist an ``AuditLog`` entry safely without breaking the request."""
    real_actor = actor if getattr(actor, "is_authenticated", False) else None
    username = actor_username or (real_actor.get_username() if real_actor else "")
    try:
        AuditLog.objects.create(
            actor=real_actor,
            actor_username=sanitize_log_text(username, 150),
            action=sanitize_log_text(action, 80),
            method=sanitize_log_text(method, 10).upper(),
            path=sanitize_log_text(path, 255),
            ip_address=_parse_valid_ip(ip_address) if ip_address else None,
            user_agent=sanitize_log_text(user_agent, 255),
            status_code=int(status_code),
            details=sanitize_log_text(details, 1000),
        )
    except Exception:
        logger.exception("Failed to write AuditLog entry for action=%s", action)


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


class ApiRateLimitMiddleware:
    """Fixed-window per-user / per-IP rate limiter for API and auth endpoints."""

    AUTH_POST_PATHS = frozenset({
        "/accounts/login/",
        "/accounts/register/",
        "/accounts/password-change/",
    })

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not getattr(settings, "RATE_LIMIT_ENABLED", True):
            return self.get_response(request)

        scope_and_limit = self._match_scope(request.path_info, request.method)
        if scope_and_limit is None:
            return self.get_response(request)

        scope, limit = scope_and_limit
        window = max(1, int(getattr(settings, "RATE_LIMIT_WINDOW_SECONDS", 60)))
        now = int(time.time())
        bucket = now // window
        reset_at = (bucket + 1) * window
        retry_after = max(1, reset_at - now)

        identity = self._identity_key(request, scope)
        cache_key = f"rl:{scope}:{identity}:{bucket}"

        if cache.add(cache_key, 1, timeout=window + 5):
            count = 1
        else:
            try:
                count = cache.incr(cache_key)
            except ValueError:
                cache.set(cache_key, 1, timeout=window + 5)
                count = 1

        if count > limit:
            if request.path_info.startswith("/api/"):
                response = JsonResponse(
                    {
                        "error": {
                            "message": "Rate limit exceeded. Please try again later.",
                            "code": 429,
                        }
                    },
                    status=429,
                )
            else:
                response = HttpResponse(
                    "Too many requests. Please try again later.",
                    status=429,
                    content_type="text/plain",
                )
            response["Retry-After"] = str(retry_after)
            response["X-RateLimit-Limit"] = str(limit)
            response["X-RateLimit-Remaining"] = "0"
            response["X-RateLimit-Reset"] = str(reset_at)
            return response

        response = self.get_response(request)
        response["X-RateLimit-Limit"] = str(limit)
        response["X-RateLimit-Remaining"] = str(max(0, limit - count))
        response["X-RateLimit-Reset"] = str(reset_at)
        return response

    def _match_scope(self, path: str, method: str):
        if path.startswith("/api/"):
            if method in _UNSAFE_METHODS:
                return ("api_write", int(getattr(settings, "RATE_LIMIT_API_WRITE", 30)))
            return ("api_read", int(getattr(settings, "RATE_LIMIT_API_READ", 120)))
        if path in self.AUTH_POST_PATHS and method == "POST":
            return ("auth_write", int(getattr(settings, "RATE_LIMIT_AUTH_WRITE", 15)))
        return None

    @staticmethod
    def _identity_key(request, scope: str) -> str:
        # Always throttle authentication POSTs by IP to defend against credential stuffing.
        if scope != "auth_write" and getattr(request, "user", None) and request.user.is_authenticated:
            return f"user:{request.user.pk}"
        return f"ip:{get_client_ip(request) or 'unknown'}"


class SecurityAuditMiddleware:
    """Logs sensitive administrative/vendor actions and security denials."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        classified = self._classify(request, response)
        if classified is not None:
            action, details = classified
            record_audit_event(
                action=action,
                method=request.method,
                path=request.path_info,
                status_code=response.status_code,
                actor=getattr(request, "user", None),
                ip_address=get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
                details=details,
            )
        return response

    @staticmethod
    def _classify(request, response):
        path = request.path_info
        method = request.method
        status = response.status_code

        if status == 429:
            return ("security.rate_limited", "Request throttled by rate limiter")
        if status == 403:
            return ("security.rbac_denied", "Access or CSRF verification denied")
        if status == 401 and path.startswith("/api/"):
            return ("security.auth_required", "Unauthenticated API request")

        if path == "/api/admin/export/orders.csv" and method == "GET":
            return ("admin.orders_export", "Exported platform-wide orders CSV")

        if path.startswith("/admin/") and method in _UNSAFE_METHODS and path != "/admin/login/":
            return ("admin.action", "Django admin state change")

        if path.startswith("/api/vendor/export/") and method == "GET":
            return ("vendor.export", "Exported vendor CSV report")

        if path.startswith("/api/vendor/") and method in _UNSAFE_METHODS:
            if path.startswith("/api/vendor/products/") and path.endswith("/delete/"):
                return ("vendor.product_deactivate", "Deactivated product via API")
            if path.startswith("/api/vendor/orders/") and path.endswith("/status/"):
                return ("vendor.order_status_change", "Updated vendor order status")
            return ("vendor.api_action", "Vendor API mutation")

        if path.startswith("/vendor/") and method in _UNSAFE_METHODS:
            if path == "/vendor/products/new/":
                return ("vendor.product_create", "Created product")
            if path.startswith("/vendor/products/") and path.endswith("/edit/"):
                return ("vendor.product_edit", "Edited product")
            if path.startswith("/vendor/products/") and path.endswith("/stock/"):
                return ("vendor.stock_adjust", "Adjusted product stock")
            return ("vendor.action", "Vendor portal mutation")

        if path == "/accounts/password-change/" and method == "POST" and status == 302:
            return ("auth.password_change", "Password updated")

        return None
