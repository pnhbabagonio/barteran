"""CSV export service.

Generates downloadable CSV reports for vendors and administrators using the
Python standard library ``csv`` module. Rows are streamed one at a time, so
memory use stays flat regardless of dataset size.

Security note: cell values starting with ``=``, ``+``, ``-``, ``@``, tab or
carriage return are prefixed with a single quote to neutralise spreadsheet
formula injection (OWASP CSV injection guidance).
"""

import csv

from django.utils import timezone

from app.models import OrderItem, Product, VendorOrder


class Echo:
    """Pseudo file-like object whose ``write`` returns the written value.

    Used with ``csv.writer`` so we can yield one CSV line at a time without
    holding the whole report in memory.
    """

    def write(self, value):
        return value


def _writer():
    return csv.writer(Echo())


def _safe(value) -> str:
    """Neutralise CSV injection payloads from user-controlled cells."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def _when(dt) -> str:
    """Format a timestamp in the project's local timezone."""
    if not dt:
        return ""
    return timezone.localtime(dt).strftime("%Y-%m-%d %H:%M")


# ---------------------------------------------------------------------------
# Vendor exports
# ---------------------------------------------------------------------------

def vendor_orders_csv(vendor):
    """Yield CSV lines for a vendor's sub-orders, one row per order line."""
    w = _writer()
    yield w.writerow([
        "order_reference", "placed_at", "customer", "status",
        "product_name", "quantity", "unit_price", "line_total",
        "vendor_subtotal",
    ])
    qs = (
        VendorOrder.objects.filter(vendor=vendor)
        .select_related("order__customer")
        .prefetch_related("items")
        .order_by("-created_at")
    )
    for vo in qs:
        placed = _when(vo.order.created_at)
        for item in vo.items.all():
            yield w.writerow([
                _safe(vo.order.reference),
                placed,
                _safe(vo.order.customer.username),
                vo.status,
                _safe(item.product_name),
                item.quantity,
                f"{item.unit_price:.2f}",
                f"{(item.unit_price * item.quantity):.2f}",
                f"{vo.subtotal:.2f}",
            ])


def vendor_products_csv(vendor):
    """Yield CSV lines for a vendor's full product catalog."""
    w = _writer()
    yield w.writerow([
        "slug", "name", "category", "price",
        "stock", "low_stock_threshold", "low_stock",
        "is_active", "created_at",
    ])
    qs = (
        Product.objects.filter(vendor=vendor)
        .select_related("category")
        .order_by("name")
    )
    for p in qs:
        yield w.writerow([
            _safe(p.slug),
            _safe(p.name),
            _safe(p.category.name),
            f"{p.price:.2f}",
            p.stock_quantity,
            p.low_stock_threshold,
            "yes" if p.is_low_stock else "no",
            "yes" if p.is_active else "no",
            p.created_at.strftime("%Y-%m-%d"),
        ])


# ---------------------------------------------------------------------------
# Admin export
# ---------------------------------------------------------------------------

def admin_orders_csv():
    """Yield CSV lines for every order line on the platform (superuser only)."""
    w = _writer()
    yield w.writerow([
        "order_reference", "placed_at", "customer", "vendor",
        "status", "product_name", "quantity", "unit_price", "line_total",
    ])
    qs = (
        OrderItem.objects
        .select_related("vendor_order__order__customer", "vendor_order__vendor")
        .order_by("-vendor_order__order__created_at")
    )
    for item in qs:
        vo = item.vendor_order
        yield w.writerow([
            _safe(vo.order.reference),
            _when(vo.order.created_at),
            _safe(vo.order.customer.username),
            _safe(vo.vendor.company_name),
            vo.status,
            _safe(item.product_name),
            item.quantity,
            f"{item.unit_price:.2f}",
            f"{(item.unit_price * item.quantity):.2f}",
        ])
