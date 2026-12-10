"""JSON endpoints, mounted at ``/api/``."""

from django.urls import path

from app.views import api

urlpatterns = [
    path("catalog/filter/", api.catalog_filter, name="api_catalog_filter"),
    path("catalog/categories/", api.catalog_categories, name="api_catalog_categories"),

    path("cart/add/", api.cart_add, name="api_cart_add"),
    path("cart/update/", api.cart_update, name="api_cart_update"),
    path("cart/remove/", api.cart_remove, name="api_cart_remove"),
    path("cart/summary/", api.cart_summary, name="api_cart_summary"),

    path("vendor/products/<int:pk>/delete/", api.vendor_product_delete, name="api_vendor_product_delete"),
    path("vendor/orders/<int:pk>/status/", api.vendor_order_status, name="api_vendor_order_status"),

    path("vendor/dashboard/daily/", api.dashboard_daily, name="api_dashboard_daily"),
    path("vendor/dashboard/monthly/", api.dashboard_monthly, name="api_dashboard_monthly"),
    path("vendor/dashboard/top/", api.dashboard_top, name="api_dashboard_top"),
    path("vendor/dashboard/status/", api.dashboard_status, name="api_dashboard_status"),

    # CSV export (extra credit)
    path("vendor/export/orders.csv", api.vendor_orders_export, name="api_vendor_orders_export"),
    path("vendor/export/products.csv", api.vendor_products_export, name="api_vendor_products_export"),
    path("admin/export/orders.csv", api.admin_orders_export, name="api_admin_orders_export"),
]
