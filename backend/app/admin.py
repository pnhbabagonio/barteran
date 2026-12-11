"""Django admin registrations."""

from django.contrib import admin

from app.models import (
    AuditLog, Cart, CartItem, Category, Order, OrderItem, Payment,
    Product, Review, StockMovement, UserProfile, VendorOrder, VendorProfile,
)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "vendor", "category", "price", "stock_quantity", "is_active")
    list_filter = ("is_active", "category", "vendor")
    search_fields = ("name", "vendor__company_name")
    autocomplete_fields = ("vendor", "category")


@admin.register(VendorProfile)
class VendorAdmin(admin.ModelAdmin):
    list_display = ("company_name", "slug", "user", "is_active")
    search_fields = ("company_name", "slug")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name",)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "action", "actor_username", "ip_address", "method", "path", "status_code")
    list_filter = ("action", "status_code", "method", "created_at")
    search_fields = ("actor_username", "ip_address", "path", "action", "details")
    readonly_fields = (
        "actor", "actor_username", "action", "method", "path",
        "ip_address", "user_agent", "status_code", "details", "created_at",
    )
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register([Cart, CartItem, Order, VendorOrder, OrderItem, Payment, Review, StockMovement, UserProfile])
