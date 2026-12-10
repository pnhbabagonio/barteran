"""Root URL configuration for Barteran."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("app.api_urls")),
    path("", include("app.urls")),
]
