"""Tests for API rate limiting and security audit logging middleware."""

import json

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from app.admin import AuditLogAdmin
from app.models import AuditLog, VendorOrder
from app.tests.factories import (
    make_cart, make_category, make_product, make_user, make_vendor,
)
from app.services.checkout import checkout

User = get_user_model()


class ApiRateLimitTests(TestCase):
    def setUp(self):
        cache.clear()
        self.vendor = make_vendor(username="rl_vendor", company="RL Co")
        self.category = make_category("RL Cat")
        self.product = make_product(
            self.vendor, category=self.category, name="RL Widget", stock=20,
        )
        self.customer_a = make_user(username="rl_cust_a", role="customer")
        self.customer_b = make_user(username="rl_cust_b", role="customer")

    def tearDown(self):
        cache.clear()

    @override_settings(RATE_LIMIT_API_READ=3, RATE_LIMIT_WINDOW_SECONDS=60)
    def test_api_read_rate_limit_returns_429_and_logs_event(self):
        for expected_remaining in ("2", "1", "0"):
            resp = self.client.get("/api/catalog/filter/")
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp["X-RateLimit-Limit"], "3")
            self.assertEqual(resp["X-RateLimit-Remaining"], expected_remaining)

        blocked = self.client.get("/api/catalog/filter/")
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("Retry-After", blocked)
        self.assertEqual(blocked["X-RateLimit-Remaining"], "0")
        self.assertEqual(blocked.json()["error"]["code"], 429)

        log = AuditLog.objects.filter(action="security.rate_limited").first()
        self.assertIsNotNone(log)
        self.assertEqual(log.status_code, 429)
        self.assertEqual(log.ip_address, "127.0.0.1")

    @override_settings(RATE_LIMIT_API_WRITE=2, RATE_LIMIT_WINDOW_SECONDS=60)
    def test_api_write_rate_limit_isolated_per_authenticated_user(self):
        self.client.force_login(self.customer_a)
        for _ in range(2):
            r = self.client.post(
                "/api/cart/add/",
                data=json.dumps({"product_id": self.product.pk, "quantity": 1}),
                content_type="application/json",
            )
            self.assertEqual(r.status_code, 200)

        blocked = self.client.post(
            "/api/cart/add/",
            data=json.dumps({"product_id": self.product.pk, "quantity": 1}),
            content_type="application/json",
        )
        self.assertEqual(blocked.status_code, 429)

        # Second authenticated user on the same IP is unaffected.
        self.client.force_login(self.customer_b)
        other = self.client.post(
            "/api/cart/add/",
            data=json.dumps({"product_id": self.product.pk, "quantity": 1}),
            content_type="application/json",
        )
        self.assertEqual(other.status_code, 200)

    @override_settings(
        RATE_LIMIT_API_READ=2,
        RATE_LIMIT_WINDOW_SECONDS=60,
        TRUST_PROXY_HEADERS=False,
    )
    def test_spoofed_x_forwarded_for_cannot_bypass_rate_limit(self):
        self.assertEqual(
            self.client.get("/api/catalog/categories/", HTTP_X_FORWARDED_FOR="1.1.1.1").status_code,
            200,
        )
        self.assertEqual(
            self.client.get("/api/catalog/categories/", HTTP_X_FORWARDED_FOR="2.2.2.2").status_code,
            200,
        )
        blocked = self.client.get(
            "/api/catalog/categories/", HTTP_X_FORWARDED_FOR="3.3.3.3",
        )
        self.assertEqual(blocked.status_code, 429)

    @override_settings(RATE_LIMIT_AUTH_WRITE=2, RATE_LIMIT_WINDOW_SECONDS=60)
    def test_auth_login_post_rate_limited(self):
        login_url = reverse("login")
        for _ in range(2):
            resp = self.client.post(login_url, {"username": "noone", "password": "bad"})
            self.assertEqual(resp.status_code, 200)

        blocked = self.client.post(login_url, {"username": "noone", "password": "bad"})
        self.assertEqual(blocked.status_code, 429)
        self.assertTrue(
            AuditLog.objects.filter(action="security.rate_limited", path=login_url).exists()
        )


class SecurityAuditTests(TestCase):
    def setUp(self):
        cache.clear()
        self.vendor = make_vendor(username="aud_vendor", company="Audit Co")
        self.category = make_category("Audit Cat")
        self.product = make_product(
            self.vendor, category=self.category, name="Audit Item", stock=10,
        )
        self.customer = make_user(username="aud_cust", role="customer")
        self.superuser = User.objects.create_superuser(
            username="aud_admin", email="admin@barteran.test", password="AdminPassword!2026",
        )

    def tearDown(self):
        cache.clear()

    def test_vendor_mutations_and_exports_are_audited(self):
        self.client.force_login(self.vendor.user)

        resp_create = self.client.post(
            reverse("vendor_product_new"),
            {
                "name": "New Audited Item",
                "category": self.category.pk,
                "description": "Created in test",
                "price": "19.99",
                "stock_quantity": "5",
                "low_stock_threshold": "2",
                "is_active": "on",
            },
        )
        self.assertEqual(resp_create.status_code, 302)
        self.assertTrue(
            AuditLog.objects.filter(
                action="vendor.product_create",
                actor=self.vendor.user,
                ip_address="127.0.0.1",
            ).exists()
        )

        resp_stock = self.client.post(
            reverse("vendor_stock_adjust", args=[self.product.pk]),
            {"delta": 5, "note": "Restock test"},
        )
        self.assertEqual(resp_stock.status_code, 302)
        self.assertTrue(
            AuditLog.objects.filter(
                action="vendor.stock_adjust",
                actor=self.vendor.user,
            ).exists()
        )

        resp_del = self.client.post(
            f"/api/vendor/products/{self.product.pk}/delete/",
            content_type="application/json",
        )
        self.assertEqual(resp_del.status_code, 200)
        self.assertTrue(
            AuditLog.objects.filter(
                action="vendor.product_deactivate",
                actor=self.vendor.user,
            ).exists()
        )

        resp_exp = self.client.get("/api/vendor/export/products.csv")
        self.assertEqual(resp_exp.status_code, 200)
        self.assertTrue(
            AuditLog.objects.filter(
                action="vendor.export",
                actor=self.vendor.user,
            ).exists()
        )

    def test_vendor_order_status_change_is_audited(self):
        cart = make_cart(self.customer, (self.product, 1))
        order = checkout(cart, self.customer, "10 Main St")
        vo = VendorOrder.objects.get(order=order, vendor=self.vendor)

        self.client.force_login(self.vendor.user)
        resp = self.client.post(
            f"/api/vendor/orders/{vo.pk}/status/",
            data=json.dumps({"status": "confirmed"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(
            AuditLog.objects.filter(
                action="vendor.order_status_change",
                actor=self.vendor.user,
                status_code=200,
            ).exists()
        )

    def test_admin_export_and_admin_action_are_audited(self):
        self.client.force_login(self.superuser)

        resp_export = self.client.get("/api/admin/export/orders.csv")
        self.assertEqual(resp_export.status_code, 200)
        self.assertTrue(
            AuditLog.objects.filter(
                action="admin.orders_export",
                actor=self.superuser,
                status_code=200,
            ).exists()
        )

        resp_admin = self.client.post(
            "/admin/app/category/add/",
            {"name": "Audited Category", "slug": "audited-category"},
        )
        self.assertIn(resp_admin.status_code, (200, 302))
        self.assertTrue(
            AuditLog.objects.filter(
                action="admin.action",
                actor=self.superuser,
                path="/admin/app/category/add/",
            ).exists()
        )

    def test_rbac_denial_and_failed_login_are_audited(self):
        self.client.force_login(self.customer)
        resp = self.client.get(reverse("vendor_dashboard"))
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(
            AuditLog.objects.filter(
                action="security.rbac_denied",
                actor=self.customer,
                status_code=403,
            ).exists()
        )

        self.client.logout()
        self.client.post(
            reverse("login"),
            {"username": "attacker\r\nfake", "password": "wrong"},
            HTTP_USER_AGENT="BadAgent\r\nInjectedHeader",
        )
        failed = AuditLog.objects.filter(action="auth.login_failed").first()
        self.assertIsNotNone(failed)
        self.assertEqual(failed.status_code, 401)
        self.assertNotIn("\n", failed.actor_username)
        self.assertNotIn("\r", failed.actor_username)
        self.assertNotIn("\n", failed.user_agent)
        self.assertNotIn("\r", failed.user_agent)

    def test_audit_log_admin_is_read_only(self):
        model_admin = AuditLogAdmin(AuditLog, admin.site)
        rf = RequestFactory()
        req = rf.get("/admin/app/auditlog/")
        req.user = self.superuser
        self.assertFalse(model_admin.has_add_permission(req))
        self.assertFalse(model_admin.has_change_permission(req))
        self.assertFalse(model_admin.has_delete_permission(req))
