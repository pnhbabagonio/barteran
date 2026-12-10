"""JSON API: filtering, pagination and cart operations."""

import json

from django.contrib.auth import get_user_model
from django.test import TestCase

from app.models import CartItem
from app.services.checkout import checkout
from app.tests.factories import make_cart, make_category, make_product, make_user, make_vendor


class CatalogFilterTests(TestCase):
    def setUp(self):
        self.vendor = make_vendor()
        self.cat_a = make_category("Electronics")
        self.cat_b = make_category("Toys")
        for i in range(25):
            make_product(
                self.vendor,
                category=self.cat_a if i % 2 == 0 else self.cat_b,
                name=f"Item {i:02d}",
                price=str(10 + i),
                stock=10,
            )

    def test_pagination_returns_12_items_per_page(self):
        resp = self.client.get("/api/catalog/filter/")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data["items"]), 12)
        self.assertEqual(data["total"], 25)
        self.assertTrue(data["has_next"])

    def test_pagination_page_3_has_1_item(self):
        resp = self.client.get("/api/catalog/filter/?page=3")
        data = resp.json()
        self.assertEqual(len(data["items"]), 1)
        self.assertFalse(data["has_next"])

    def test_search_filter(self):
        resp = self.client.get("/api/catalog/filter/?q=Item+05")
        data = resp.json()
        self.assertEqual(data["total"], 1)

    def test_category_filter(self):
        resp = self.client.get(f"/api/catalog/filter/?category={self.cat_a.slug}")
        data = resp.json()
        self.assertEqual(data["total"], 13)

    def test_price_range_filter(self):
        resp = self.client.get("/api/catalog/filter/?min_price=20&max_price=25")
        data = resp.json()
        self.assertEqual(data["total"], 6)

    def test_invalid_page_returns_400(self):
        resp = self.client.get("/api/catalog/filter/?page=zero")
        self.assertEqual(resp.status_code, 400)


class CartAPITests(TestCase):
    def setUp(self):
        self.vendor = make_vendor()
        self.product = make_product(self.vendor, name="Cartable", price="5.00", stock=3)
        self.customer = make_user(username="cust", role="customer")
        self.client.force_login(self.customer)

    def _post(self, url, body):
        return self.client.post(
            url, data=json.dumps(body), content_type="application/json",
        )

    def test_add_and_summary(self):
        resp = self._post("/api/cart/add/", {"product_id": self.product.pk, "quantity": 2})
        self.assertEqual(resp.status_code, 200)
        summary = resp.json()["summary"]
        self.assertEqual(summary["count"], 2)
        self.assertEqual(summary["total"], "10.00")

    def test_add_over_stock_rejected(self):
        resp = self._post("/api/cart/add/", {"product_id": self.product.pk, "quantity": 10})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("available", resp.json()["error"]["message"].lower())

    def test_update_quantity(self):
        self._post("/api/cart/add/", {"product_id": self.product.pk, "quantity": 1})
        item = CartItem.objects.get()
        resp = self._post("/api/cart/update/", {"item_id": item.pk, "quantity": 3})
        self.assertEqual(resp.status_code, 200)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 3)

    def test_remove(self):
        self._post("/api/cart/add/", {"product_id": self.product.pk, "quantity": 1})
        item = CartItem.objects.get()
        resp = self._post("/api/cart/remove/", {"item_id": item.pk})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_invalid_json_returns_400(self):
        resp = self.client.post(
            "/api/cart/add/", data="not-json", content_type="application/json",
        )
        self.assertEqual(resp.status_code, 400)



# ===========================================================================
# CSV export (extra credit)
# ===========================================================================

class CSVExportTests(TestCase):
    def setUp(self):
        self.vendor = make_vendor(username="v1", company="Test Vendor")
        self.vendor_user = self.vendor.user
        self.product = make_product(self.vendor, name="Widget One", price="10.00", stock=5)
        self.customer = make_user("c1", role="customer")
        cart = make_cart(self.customer, (self.product, 2))
        checkout(cart, self.customer)

    def _consume(self, resp):
        return b"".join(resp.streaming_content).decode("utf-8")

    def test_vendor_orders_csv(self):
        self.client.force_login(self.vendor_user)
        resp = self.client.get("/api/vendor/export/orders.csv")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/csv", resp["Content-Type"])
        self.assertIn("attachment", resp["Content-Disposition"])
        content = self._consume(resp)
        self.assertIn("order_reference", content)
        self.assertIn("Widget One", content)

    def test_vendor_products_csv(self):
        self.client.force_login(self.vendor_user)
        resp = self.client.get("/api/vendor/export/products.csv")
        self.assertEqual(resp.status_code, 200)
        content = self._consume(resp)
        self.assertIn("Widget One", content)
        self.assertIn("test-vendor", content)

    def test_customer_cannot_export(self):
        self.client.force_login(self.customer)
        resp = self.client.get("/api/vendor/export/orders.csv")
        self.assertEqual(resp.status_code, 403)

    def test_anonymous_cannot_export(self):
        resp = self.client.get("/api/vendor/export/orders.csv")
        self.assertEqual(resp.status_code, 401)

    def test_admin_export_requires_superuser(self):
        self.client.force_login(self.vendor_user)
        resp = self.client.get("/api/admin/export/orders.csv")
        self.assertEqual(resp.status_code, 403)

        su = get_user_model().objects.create_superuser(
            username="root", email="root@x.com", password="pass-1234",
        )
        self.client.force_login(su)
        resp = self.client.get("/api/admin/export/orders.csv")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("order_reference", self._consume(resp))

    def test_csv_injection_is_neutralised(self):
        make_product(self.vendor, name="=cmd|calc", price="1.00", stock=1)
        self.client.force_login(self.vendor_user)
        resp = self.client.get("/api/vendor/export/products.csv")
        content = self._consume(resp)
        self.assertIn("'=cmd|calc", content)
