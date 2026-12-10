"""Django admin registrations."""

from django.contrib import admin

from app.models import (
    Cart, CartItem, Category, Order, OrderItem, Payment,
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


admin.site.register([Cart, CartItem, Order, VendorOrder, OrderItem, Payment, Review, StockMovement, UserProfile])
