"""Import the Olist Brazilian e-commerce dataset as Barteran demo data.

Usage:
    python manage.py import_olist
    python manage.py import_olist --csv-dir path/to/csvs
    python manage.py import_olist --reset

Idempotent via natural keys: VendorProfile.slug, Product.slug, Order.external_id.
"""

import csv
import hashlib
import random
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from app.models import (
    Category, Order, OrderItem, Payment, Product, Review, UserProfile,
    UserRole, VendorOrder, VendorProfile,
)

User = get_user_model()

TOP_SELLERS = 20
MAX_ORDERS = 8000
VALID_ORDER_STATUSES = {"delivered", "shipped"}

CSV_FILES = {
    "sellers": "olist_sellers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "categories": "product_category_name_translation.csv",
    "orders": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "customers": "olist_customers_dataset.csv",
}


def _parse_dt(value):
    value = (value or "").strip()
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _parse_decimal(value, default="0"):
    try:
        return Decimal(value)
    except (InvalidOperation, TypeError):
        return Decimal(default)


def _seeded_rng(key):
    h = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return random.Random(int(h[:16], 16))


def _short_code(external_id, length=6):
    return external_id[:length].upper()


def _read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as handle:
        yield from csv.DictReader(handle)


class Command(BaseCommand):
    help = "Import the Olist dataset as Barteran demo data (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--csv-dir",
            default=str(Path(settings.BASE_DIR) / "data" / "raw"),
            help="Directory containing the raw Olist CSV files.",
        )
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete previously imported data before re-importing.",
        )

    def handle(self, *args, **options):
        csv_dir = Path(options["csv_dir"]).resolve()
        missing = [name for name in CSV_FILES.values() if not (csv_dir / name).exists()]
        if missing:
            raise CommandError(
                f"Missing CSV file(s) in {csv_dir}:\n  " + "\n  ".join(missing) + "\n\n"
                "Download the Olist dataset from "
                "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce "
                "(free Kaggle login required), unzip it, and place the CSVs in "
                "backend/data/raw/."
            )

        if options["reset"]:
            self._reset_imported_data()

        self.stdout.write(self.style.MIGRATE_HEADING("Loading CSVs..."))
        tables = {key: list(_read_csv(csv_dir / filename)) for key, filename in CSV_FILES.items()}
        self.stdout.write(
            "  sellers={}  orders={}  items={}".format(
                len(tables["sellers"]), len(tables["orders"]), len(tables["items"])
            )
        )

        seller_order_ids = {}
        for item in tables["items"]:
            seller_order_ids.setdefault(item["seller_id"], set()).add(item["order_id"])
        top_sellers = sorted(
            seller_order_ids.items(), key=lambda kv: len(kv[1]), reverse=True
        )[:TOP_SELLERS]
        seller_ids = {sid for sid, _ in top_sellers}
        self.stdout.write(f"  selected {len(seller_ids)} sellers")

        order_status = {row["order_id"]: row["order_status"] for row in tables["orders"]}
        selected_order_ids = set()
        for _, order_ids in top_sellers:
            for oid in order_ids:
                if order_status.get(oid) in VALID_ORDER_STATUSES:
                    selected_order_ids.add(oid)
                    if len(selected_order_ids) >= MAX_ORDERS:
                        break
            if len(selected_order_ids) >= MAX_ORDERS:
                break
        self.stdout.write(f"  selected {len(selected_order_ids)} delivered/shipped orders")

        order_rows = {row["order_id"]: row for row in tables["orders"]}
        newest_dt = max(
            (_parse_dt(order_rows[oid]["order_purchase_timestamp"]) for oid in selected_order_ids),
            default=None,
        )
        if newest_dt is None:
            raise CommandError("No valid order timestamps found in the CSV.")
        now_naive = timezone.now().replace(tzinfo=None)
        target = now_naive - timedelta(days=3)
        date_shift = target - newest_dt
        self.stdout.write(f"  date shift = {date_shift}")

        translation = {
            row["product_category_name"]: row["product_category_name_english"]
            for row in tables["categories"]
        }

        with transaction.atomic():
            categories = self._import_categories(translation)
            vendors = self._import_vendors(tables["sellers"], seller_ids)
            products = self._import_products(
                tables["products"], tables["items"], selected_order_ids,
                seller_ids, categories, vendors,
            )
            self._import_orders(
                tables, selected_order_ids, seller_ids, products, vendors, date_shift,
            )
            self._create_demo_accounts(vendors)

        self.stdout.write(self.style.SUCCESS("Import complete."))

    def _reset_imported_data(self):
        self.stdout.write(self.style.WARNING("Resetting previously imported data..."))
        Order.objects.filter(external_id__isnull=False).delete()
        VendorOrder.objects.filter(vendor__slug__startswith="olist-").delete()
        Product.objects.filter(slug__startswith="olist-").delete()
        VendorProfile.objects.filter(slug__startswith="olist-").delete()

    def _import_categories(self, translation):
        categories = {}
        for pt_name, en_name in translation.items():
            name = en_name.strip() or pt_name.strip()
            if not name:
                continue
            slug = slugify(name)[:120]
            category, _ = Category.objects.update_or_create(
                slug=slug, defaults={"name": name},
            )
            categories[pt_name] = category
        return categories

    def _import_vendors(self, seller_rows, seller_ids):
        vendors = {}
        for row in seller_rows:
            seller_id = row["seller_id"]
            if seller_id not in seller_ids:
                continue
            slug = f"olist-{seller_id}"
            city = (row.get("seller_city") or "").strip().title()
            state = (row.get("seller_state") or "").strip().upper()
            display = f"Vendor {_short_code(seller_id)}"
            location = ", ".join(part for part in (city, state) if part)
            vendor_user = self._get_or_create_import_user(
                username=f"vendor_{seller_id[:10]}",
                first_name=display,
            )
            vendor, _ = VendorProfile.objects.update_or_create(
                slug=slug,
                defaults={
                    "user": vendor_user,
                    "company_name": display,
                    "description": (
                        f"Independent seller based in {location}." if location
                        else "Independent seller."
                    ),
                    "is_active": True,
                },
            )
            vendors[seller_id] = vendor
        return vendors

    def _import_products(self, product_rows, item_rows, selected_order_ids,
                         seller_ids, categories, vendors):
        product_to_seller = {}
        for row in item_rows:
            if row["order_id"] not in selected_order_ids:
                continue
            if row["seller_id"] not in seller_ids:
                continue
            product_to_seller.setdefault(row["product_id"], row["seller_id"])

        product_rows_by_id = {row["product_id"]: row for row in product_rows}
        products = {}
        for product_id, seller_id in product_to_seller.items():
            row = product_rows_by_id.get(product_id)
            if not row:
                continue
            category_key = (row.get("product_category_name") or "").strip()
            category = categories.get(category_key)
            if category is None:
                category, _ = Category.objects.update_or_create(
                    slug="uncategorized", defaults={"name": "Uncategorized"},
                )
            vendor = vendors.get(seller_id)
            if vendor is None:
                continue

            rng = _seeded_rng(product_id)
            stock = rng.randint(5, 200)
            threshold = rng.randint(3, 10)
            code = _short_code(product_id)
            name = f"{category.name} - {code}"
            slug = f"olist-{product_id}"[:220]

            prices = [
                _parse_decimal(r["price"])
                for r in item_rows
                if r["product_id"] == product_id and r["order_id"] in selected_order_ids
            ]
            prices = [p for p in prices if p > 0]
            price = (
                (sum(prices) / len(prices)).quantize(Decimal("0.01"))
                if prices else Decimal("9.99")
            )

            product, _ = Product.objects.update_or_create(
                slug=slug,
                defaults={
                    "vendor": vendor,
                    "category": category,
                    "name": name,
                    "description": (
                        f"Imported from the Olist dataset. Category: {category.name}. "
                        "Simulated stock for demo purposes."
                    ),
                    "price": price,
                    "stock_quantity": stock,
                    "low_stock_threshold": threshold,
                    "is_active": True,
                },
            )
            products[product_id] = product
        return products

    def _import_orders(self, tables, selected_order_ids, seller_ids,
                       products, vendors, date_shift):
        order_rows = {row["order_id"]: row for row in tables["orders"]}
        customer_rows = {row["customer_id"]: row for row in tables["customers"]}
        items_by_order = {}
        for row in tables["items"]:
            if row["order_id"] in selected_order_ids and row["seller_id"] in seller_ids:
                items_by_order.setdefault(row["order_id"], []).append(row)
        reviews_by_order = {}
        for row in tables["reviews"]:
            if row["order_id"] in selected_order_ids:
                reviews_by_order.setdefault(row["order_id"], []).append(row)

        imported = 0
        for order_id in selected_order_ids:
            row = order_rows.get(order_id)
            items = items_by_order.get(order_id, [])
            if not row or not items:
                continue

            purchase_dt = _parse_dt(row["order_purchase_timestamp"])
            if not purchase_dt:
                continue
            shifted = timezone.make_aware(purchase_dt + date_shift)

            customer_row = customer_rows.get(row["customer_id"]) or {}
            customer = self._get_or_create_import_user(
                username=f"cust_{row['customer_id'][:12]}",
                first_name=(customer_row.get("customer_city") or "Customer").title(),
            )

            address = ", ".join(
                part for part in (
                    customer_row.get("customer_city", "").title(),
                    customer_row.get("customer_state", "").upper(),
                    customer_row.get("customer_zip_code_prefix", ""),
                ) if part
            )

            order, _ = Order.objects.update_or_create(
                external_id=order_id,
                defaults={
                    "customer": customer,
                    "status": Order.Status.PAID,
                    "shipping_address": address,
                    "total": Decimal("0.00"),
                },
            )
            Order.objects.filter(pk=order.pk).update(created_at=shifted, updated_at=shifted)
            VendorOrder.objects.filter(order=order).delete()

            by_vendor = {}
            for item in items:
                by_vendor.setdefault(item["seller_id"], []).append(item)

            order_total = Decimal("0.00")
            for seller_id, seller_items in by_vendor.items():
                vendor = vendors.get(seller_id)
                if vendor is None:
                    continue
                v_status = (
                    VendorOrder.Status.DELIVERED
                    if row["order_status"] == "delivered"
                    else VendorOrder.Status.SHIPPED
                )
                vendor_order = VendorOrder.objects.create(
                    order=order, vendor=vendor, status=v_status,
                )
                subtotal = Decimal("0.00")
                for item in seller_items:
                    product = products.get(item["product_id"])
                    if product is None:
                        continue
                    price = _parse_decimal(item["price"])
                    # Olist line items do not carry a quantity; each row is one unit.
                    quantity = 1
                    OrderItem.objects.create(
                        vendor_order=vendor_order,
                        product=product,
                        product_name=product.name,
                        unit_price=price,
                        quantity=quantity,
                    )
                    subtotal += price * quantity
                vendor_order.subtotal = subtotal
                vendor_order.save(update_fields=["subtotal"])
                order_total += subtotal

            order.total = order_total
            order.save(update_fields=["total"])

            Payment.objects.update_or_create(
                order=order,
                defaults={
                    "amount": order_total,
                    "method": "simulated",
                    "status": Payment.Status.SUCCEEDED,
                    "reference": f"SIM-{order.reference}",
                },
            )

            review_rows = reviews_by_order.get(order_id, [])
            if review_rows and order_total > 0:
                review = review_rows[0]
                score = int(_parse_decimal(review.get("review_score", "0"))) or 0
                if 1 <= score <= 5:
                    first_item = (
                        OrderItem.objects.filter(vendor_order__order=order)
                        .select_related("product")
                        .first()
                    )
                    if first_item:
                        Review.objects.update_or_create(
                            order_item=first_item,
                            defaults={
                                "customer": customer,
                                "product": first_item.product,
                                "rating": score,
                                "body": (review.get("review_comment_message") or "").strip()[:2000],
                            },
                        )

            imported += 1
            if imported % 500 == 0:
                self.stdout.write(f"  imported {imported} orders...")

        self.stdout.write(self.style.SUCCESS(f"  imported {imported} orders total"))

    def _get_or_create_import_user(self, username, first_name=""):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"first_name": first_name[:150], "is_active": False},
        )
        if created:
            user.set_unusable_password()
            user.save(update_fields=["password"])
            UserProfile.objects.get_or_create(user=user, defaults={"role": UserRole.CUSTOMER})
        return user

    def _create_demo_accounts(self, vendors):
        vendor_usernames = sorted(vendors.keys())[:2]
        for idx, seller_id in enumerate(vendor_usernames, start=1):
            vendor = vendors[seller_id]
            username = f"vendor{idx}"
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": f"Demo Vendor {idx}",
                    "email": f"vendor{idx}@barteran.test",
                    "is_active": True,
                },
            )
            if created:
                user.set_password("BarteranDemo!2026")
                user.save()
            UserProfile.objects.update_or_create(
                user=user, defaults={"role": UserRole.VENDOR},
            )
            vendor.user = user
            vendor.save(update_fields=["user"])

        for idx in range(1, 4):
            username = f"customer{idx}"
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": f"Demo Customer {idx}",
                    "email": f"customer{idx}@barteran.test",
                    "is_active": True,
                },
            )
            if created:
                user.set_password("BarteranDemo!2026")
                user.save()
            UserProfile.objects.update_or_create(
                user=user, defaults={"role": UserRole.CUSTOMER},
            )
        self.stdout.write(self.style.SUCCESS(
            "Demo accounts ready: vendor1/vendor2 (password BarteranDemo!2026), "
            "customer1/customer2/customer3 (same password)."
        ))


