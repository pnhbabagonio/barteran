"""Importer runs against a tiny sample of Olist CSVs."""

import csv
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from app.models import Order, Product, VendorProfile

User = get_user_model()

SAMPLE = {
    "olist_sellers_dataset.csv": [
        ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
        ["s1", "12345", "sao paulo", "SP"],
        ["s2", "67890", "rio de janeiro", "RJ"],
    ],
    "product_category_name_translation.csv": [
        ["product_category_name", "product_category_name_english"],
        ["cama_mesa_banho", "bed_bath_table"],
    ],
    "olist_products_dataset.csv": [
        ["product_id", "product_category_name"],
        ["p1", "cama_mesa_banho"],
        ["p2", "cama_mesa_banho"],
    ],
    "olist_orders_dataset.csv": [
        ["order_id", "customer_id", "order_status", "order_purchase_timestamp"],
        ["o1", "c1", "delivered", "2018-01-01 12:00:00"],
        ["o2", "c1", "delivered", "2018-01-05 08:30:00"],
    ],
    "olist_order_items_dataset.csv": [
        ["order_id", "order_item_id", "product_id", "seller_id", "price"],
        ["o1", "1", "p1", "s1", "100.00"],
        ["o2", "1", "p2", "s2", "50.00"],
    ],
    "olist_order_reviews_dataset.csv": [
        ["review_id", "order_id", "review_score", "review_comment_message"],
        ["r1", "o1", "5", "great"],
    ],
    "olist_customers_dataset.csv": [
        ["customer_id", "customer_city", "customer_state", "customer_zip_code_prefix"],
        ["c1", "sao paulo", "SP", "01000"],
    ],
}


class ImporterTests(TestCase):
    def _write_fixtures(self, tmp_dir):
        for filename, rows in SAMPLE.items():
            with (tmp_dir / filename).open("w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows(rows)

    def test_import_creates_expected_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._write_fixtures(Path(tmp))
            call_command("import_olist", csv_dir=tmp)

        self.assertGreaterEqual(
            VendorProfile.objects.filter(slug__startswith="olist-").count(), 2,
        )
        self.assertEqual(
            Product.objects.filter(slug__startswith="olist-").count(), 2,
        )
        self.assertEqual(
            Order.objects.filter(external_id__isnull=False).count(), 2,
        )
        self.assertTrue(User.objects.filter(username="vendor1").exists())
        self.assertTrue(User.objects.filter(username="customer1").exists())

    def test_import_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._write_fixtures(Path(tmp))
            call_command("import_olist", csv_dir=tmp)
            first_vendor_count = VendorProfile.objects.count()
            first_product_count = Product.objects.count()
            first_order_count = Order.objects.count()

            call_command("import_olist", csv_dir=tmp)

        self.assertEqual(VendorProfile.objects.count(), first_vendor_count)
        self.assertEqual(Product.objects.count(), first_product_count)
        self.assertEqual(Order.objects.count(), first_order_count)

    def test_missing_csv_raises_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(Exception) as ctx:
                call_command("import_olist", csv_dir=tmp)
        self.assertIn("Kaggle", str(ctx.exception))

