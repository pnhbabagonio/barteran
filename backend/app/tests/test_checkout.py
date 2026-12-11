"""Checkout success and rollback behaviour."""

import json
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from app.models import (
    Cart, Order, Payment, StockMovement, VendorOrder,
)
from app.services.checkout import CheckoutError, checkout
from app.tests.factories import make_cart, make_product, make_user, make_vendor


class CheckoutSuccessTests(TestCase):
    def setUp(self):
        self.vendor_a = make_vendor(username="vendor_a", company="Alpha")
        self.vendor_b = make_vendor(username="vendor_b", company="Beta")
        self.product_a = make_product(self.vendor_a, name="Alpha One", price="10.00", stock=5)
        self.product_b = make_product(self.vendor_b, name="Beta Two", price="7.50", stock=8)
        self.customer = make_user(username="cust", role="customer")
        self.cart = make_cart(self.customer, (self.product_a, 2), (self.product_b, 3))

    def test_checkout_creates_order_split_per_vendor(self):
        order = checkout(self.cart, self.customer, "1 Sample St")
        self.assertEqual(order.vendor_orders.count(), 2)
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertEqual(order.total, Decimal("42.50"))

        self.product_a.refresh_from_db()
        self.product_b.refresh_from_db()
        self.assertEqual(self.product_a.stock_quantity, 3)
        self.assertEqual(self.product_b.stock_quantity, 5)

        payment = Payment.objects.get(order=order)
        self.assertEqual(payment.status, Payment.Status.SUCCEEDED)
        self.assertEqual(payment.amount, Decimal("42.50"))

        self.assertEqual(Cart.objects.get(user=self.customer).items.count(), 0)
        self.assertEqual(
            StockMovement.objects.filter(reason=StockMovement.Reason.SALE).count(), 2,
        )

    def test_unit_price_snapshot_survives_product_price_change(self):
        order = checkout(self.cart, self.customer)
        self.product_a.refresh_from_db()
        self.product_a.price = Decimal("99.00")
        self.product_a.save(update_fields=["price"])
        item = order.vendor_orders.get(vendor=self.vendor_a).items.get()
        self.assertEqual(item.unit_price, Decimal("10.00"))


class CheckoutRollbackTests(TestCase):
    def setUp(self):
        self.vendor = make_vendor()
        self.p1 = make_product(self.vendor, name="Available", price="5.00", stock=10)
        self.p2 = make_product(self.vendor, name="Scarce", price="3.00", stock=1)
        self.customer = make_user(username="c", role="customer")

    def test_rollback_when_one_item_out_of_stock(self):
        cart = make_cart(self.customer, (self.p1, 2), (self.p2, 5))
        with self.assertRaises(CheckoutError):
            checkout(cart, self.customer)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(VendorOrder.objects.count(), 0)
        self.p1.refresh_from_db()
        self.p2.refresh_from_db()
        self.assertEqual(self.p1.stock_quantity, 10)
        self.assertEqual(self.p2.stock_quantity, 1)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_empty_cart_raises(self):
        empty = Cart.objects.create(user=self.customer)
        with self.assertRaises(CheckoutError):
            checkout(empty, self.customer)

    def test_inactive_product_blocks_checkout(self):
        cart = make_cart(self.customer, (self.p1, 1))
        self.p1.is_active = False
        self.p1.save(update_fields=["is_active"])
        with self.assertRaises(CheckoutError):
            checkout(cart, self.customer)

    def test_checkout_view_rejects_empty_shipping_address(self):
        make_cart(self.customer, (self.p1, 1))
        self.client.force_login(self.customer)
        resp = self.client.post(reverse("checkout"), {"shipping_address": "   "})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)

    def test_delivering_all_vendor_orders_completes_parent_order(self):
        cart = make_cart(self.customer, (self.p1, 1))
        order = checkout(cart, self.customer, "123 Sample St")
        vo = order.vendor_orders.get()
        self.client.force_login(self.vendor.user)
        for next_status in (
            VendorOrder.Status.CONFIRMED,
            VendorOrder.Status.PACKED,
            VendorOrder.Status.SHIPPED,
            VendorOrder.Status.DELIVERED,
        ):
            r = self.client.post(
                f"/api/vendor/orders/{vo.pk}/status/",
                data=json.dumps({"status": next_status}),
                content_type="application/json",
            )
            self.assertEqual(r.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.COMPLETED)
