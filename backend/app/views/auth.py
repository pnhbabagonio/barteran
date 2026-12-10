"""Authentication views: login, logout, register, password change."""

from django.contrib.auth import login
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.urls import reverse_lazy
from django.utils.text import slugify
from django.views.generic import CreateView

from app.forms import RegistrationForm
from app.models import UserProfile, UserRole, VendorProfile


class BarteranLoginView(LoginView):
    template_name = "auth/login.html"
    redirect_authenticated_user = True

    def get_success_url(self):
        url = self.get_redirect_url()
        if url:
            return url
        user = self.request.user
        if user.is_superuser:
            return "/admin/"
        try:
            if user.profile.role == UserRole.VENDOR:
                return "/vendor/"
        except UserProfile.DoesNotExist:
            pass
        return "/catalog/"


class BarteranLogoutView(LogoutView):
    next_page = reverse_lazy("home")


class BarteranPasswordChangeView(PasswordChangeView):
    template_name = "auth/password_change.html"
    success_url = reverse_lazy("home")


class RegisterView(CreateView):
    form_class = RegistrationForm
    template_name = "auth/register.html"
    success_url = reverse_lazy("home")

    def form_valid(self, form):
        response = super().form_valid(form)
        user = self.object
        role = form.cleaned_data["role"]

        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.role = role
        profile.save()

        if role == UserRole.VENDOR:
            base = slugify(form.cleaned_data["company_name"])[:110] or "vendor"
            slug = base
            i = 2
            while VendorProfile.objects.filter(slug=slug).exists():
                slug = f"{base}-{i}"
                i += 1
            VendorProfile.objects.create(
                user=user,
                company_name=form.cleaned_data["company_name"].strip(),
                slug=slug,
                description=form.cleaned_data.get("description", "").strip(),
            )

        login(self.request, user)
        return response
