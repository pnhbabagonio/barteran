"""Role-based access control tests."""

from django.test import TestCase
from django.urls import reverse

from app.tests.factories import make_product, make_user, make_vendor


class RBACTests(TestCase):
    def setUp(self):
        self.vendor_a_user = make_user(username="va", role="vendor")
        self.vendor_a = make_vendor(username="va_company", company="A Co")
        self.vendor_a.user = self.vendor_a_user
        self.vendor_a.save()
        self.customer = make_user(username="c1", role="customer")

    def test_anonymous_user_redirected_from_vendor_dashboard(self):
        resp = self.client.get(reverse("vendor_dashboard"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("login"), resp.url)

    def test_anonymous_user_redirected_from_customer_cart(self):
        resp = self.client.get(reverse("cart"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("login"), resp.url)

    def test_customer_cannot_access_vendor_dashboard(self):
        self.client.force_login(self.customer)
        resp = self.client.get(reverse("vendor_dashboard"))
        self.assertEqual(resp.status_code, 403)
        self.assertTemplateUsed(resp, "errors/403.html")

    def test_vendor_cannot_access_customer_cart(self):
        self.client.force_login(self.vendor_a_user)
        resp = self.client.get(reverse("cart"))
        self.assertEqual(resp.status_code, 403)

    def test_vendor_cannot_see_other_vendors_products(self):
        other_vendor = make_vendor(username="vb_company", company="B Co")
        other_product = make_product(other_vendor, name="B Widget")
        self.client.force_login(self.vendor_a_user)
        resp = self.client.get(reverse("vendor_product_edit", args=[other_product.pk]))
        self.assertEqual(resp.status_code, 404)

    def test_anonymous_api_returns_json_401(self):
        resp = self.client.post(
            "/api/cart/add/", data="{}", content_type="application/json",
        )
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp["Content-Type"].split(";")[0], "application/json")

    def test_wrong_role_api_returns_json_403(self):
        self.client.force_login(self.vendor_a_user)
        resp = self.client.get("/api/cart/summary/")
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json()["error"]["code"], 403)

    def test_favicon_not_redirected_to_login(self):
        resp = self.client.get("/favicon.ico")
        self.assertNotEqual(resp.status_code, 302)
