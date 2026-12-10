"""View decorators that complement the RBAC middleware."""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponseForbidden, JsonResponse

from app.middleware import get_user_role


def require_role(role: str):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            actual = get_user_role(request.user)
            if actual is None:
                return JsonResponse(
                    {"error": {"message": "Authentication required.", "code": 401}},
                    status=401,
                )
            if actual not in (role, "superuser"):
                return JsonResponse(
                    {"error": {"message": "Permission denied.", "code": 403}},
                    status=403,
                )
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


def require_role_html(role: str):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            actual = get_user_role(request.user)
            if actual is None:
                return redirect_to_login(request.get_full_path())
            if actual not in (role, "superuser"):
                return HttpResponseForbidden(
                    "You do not have permission to access this page."
                )
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
