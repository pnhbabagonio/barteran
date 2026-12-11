"""Signal receivers for UserProfile creation and authentication auditing."""

from django.contrib.auth import get_user_model
from django.contrib.auth.signals import (
    user_logged_in,
    user_logged_out,
    user_login_failed,
)
from django.db.models.signals import post_save
from django.dispatch import receiver

from app.middleware import get_client_ip, get_user_role, record_audit_event
from app.models import UserProfile

User = get_user_model()


@receiver(post_save, sender=User)
def ensure_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.get_or_create(user=instance)


@receiver(user_logged_in)
def audit_user_logged_in(sender, request, user, **kwargs):
    role = get_user_role(user) or "unknown"
    record_audit_event(
        action="auth.login",
        method=request.method if request else "POST",
        path=request.path_info if request else "/accounts/login/",
        status_code=302,
        actor=user,
        ip_address=get_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", "") if request else "",
        details=f"role={role}",
    )


@receiver(user_login_failed)
def audit_user_login_failed(sender, credentials, request, **kwargs):
    attempted = (credentials or {}).get("username", "")
    record_audit_event(
        action="auth.login_failed",
        method=request.method if request else "POST",
        path=request.path_info if request else "/accounts/login/",
        status_code=401,
        actor=None,
        actor_username=attempted,
        ip_address=get_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", "") if request else "",
        details="Invalid login attempt",
    )


@receiver(user_logged_out)
def audit_user_logged_out(sender, request, user, **kwargs):
    if not user:
        return
    record_audit_event(
        action="auth.logout",
        method=request.method if request else "POST",
        path=request.path_info if request else "/accounts/logout/",
        status_code=302,
        actor=user,
        ip_address=get_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", "") if request else "",
        details="User logged out",
    )
