"""Concurrent checkout must never oversell."""

import threading

from django.db import connections
from django.test import TransactionTestCase

from app.models import Order, Product
from app.services.checkout import CheckoutError, checkout
from app.tests.factories import make_cart, make_product, make_user, make_vendor


class ConcurrentStockTests(TransactionTestCase):
    def setUp(self):
        self.vendor = make_vendor()
        self.product = make_product(self.vendor, name="Limited", price="4.00", stock=1)

    def _attempt_checkout(self, username, results):
        try:
            user = make_user(username=username, role="customer")
            cart = make_cart(user, (self.product, 1))
            checkout(cart, user)
            results.append(("ok", username))
        except CheckoutError as exc:
            results.append(("err", str(exc)))
        finally:
            connections.close_all()

    def test_concurrent_checkout_only_one_succeeds(self):
        results = []
        threads = [
            threading.Thread(target=self._attempt_checkout, args=(f"user{i}", results))
            for i in range(3)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        successes = [r for r in results if r[0] == "ok"]
        failures = [r for r in results if r[0] == "err"]
        self.assertEqual(len(successes), 1, f"Expected exactly 1 success, got: {results}")
        self.assertEqual(len(failures), 2)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 0)
        self.assertEqual(Order.objects.count(), 1)
