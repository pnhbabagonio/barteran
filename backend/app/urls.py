"""Public app URLs. API URLs are mounted separately under ``/api/``."""

from django.urls import path

from app.views import (
    auth as auth_views,
    customer as customer_views,
    public as public_views,
    vendor as vendor_views,
)

urlpatterns = [
    path("", public_views.landing, name="home"),
    path("catalog/", public_views.catalog, name="catalog"),
    path("catalog/<slug:slug>/", public_views.product_detail, name="product_detail"),

    path("accounts/login/", auth_views.BarteranLoginView.as_view(), name="login"),
    path("accounts/logout/", auth_views.BarteranLogoutView.as_view(), name="logout"),
    path("accounts/register/", auth_views.RegisterView.as_view(), name="register"),
    path(
        "accounts/password-change/",
        auth_views.BarteranPasswordChangeView.as_view(),
        name="password_change",
    ),

    path("customer/cart/", customer_views.cart_view, name="cart"),
    path("customer/checkout/", customer_views.checkout_view, name="checkout"),
    path("customer/orders/", customer_views.order_list, name="order_list"),
    path("customer/orders/<str:reference>/", customer_views.order_detail, name="order_detail"),
    path(
        "customer/orders/item/<int:item_id>/review/",
        customer_views.submit_review,
        name="submit_review",
    ),

    path("vendor/", vendor_views.dashboard, name="vendor_dashboard"),
    path("vendor/products/", vendor_views.product_list, name="vendor_products"),
    path("vendor/products/new/", vendor_views.product_create, name="vendor_product_new"),
    path("vendor/products/<int:pk>/edit/", vendor_views.product_edit, name="vendor_product_edit"),
    path("vendor/products/<int:pk>/stock/", vendor_views.stock_adjust, name="vendor_stock_adjust"),
    path("vendor/orders/", vendor_views.order_list, name="vendor_orders"),
    path("vendor/orders/<int:pk>/", vendor_views.order_detail, name="vendor_order_detail"),
]
