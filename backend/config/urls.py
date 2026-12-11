"""Root URL configuration for Barteran."""

from django.contrib import admin
from django.shortcuts import render
from django.urls import include, path


def custom_403(request, exception=None):
    return render(request, "errors/403.html", status=403)


def custom_404(request, exception=None):
    return render(request, "errors/404.html", status=404)


handler403 = custom_403
handler404 = custom_404

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("app.api_urls")),
    path("", include("app.urls")),
]
