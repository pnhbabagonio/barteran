"""JSON API: filtering, pagination and cart operations."""

import json

from django.test import TestCase

from app.models import CartItem
from app.tests.factories import make_category, make_product, make_user, make_vendor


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
