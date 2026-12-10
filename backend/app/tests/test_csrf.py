"""CSRF rejection on fetch endpoints and form POSTs."""

from django.test import Client, TestCase

from app.tests.factories import make_product, make_user, make_vendor


class CSRFEnforcementTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.customer = make_user(username="cc", role="customer")
        self.vendor = make_vendor()
        self.product = make_product(self.vendor, name="CSRF Test", stock=10)
        self.client.force_login(self.customer)

    def test_cart_add_without_csrf_rejected(self):
        resp = self.client.post(
            "/api/cart/add/",
            data='{"product_id": %d, "quantity": 1}' % self.product.pk,
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_cart_add_with_csrf_accepted(self):
        self.client.get("/")
        token = self.client.cookies["csrftoken"].value
        resp = self.client.post(
            "/api/cart/add/",
            data='{"product_id": %d, "quantity": 1}' % self.product.pk,
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(resp.status_code, 200)
