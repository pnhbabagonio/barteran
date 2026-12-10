"""Aggregate queries used by the vendor dashboard."""

from datetime import date

from django.db.models import Count, DecimalField, F, Sum
from django.db.models.functions import Coalesce, TruncDate, TruncMonth

from app.models import OrderItem, VendorOrder

REVENUE_STATUSES = [
    s for s in VendorOrder.Status.values if s != VendorOrder.Status.CANCELLED
]


def _base_items(vendor):
    return (
        OrderItem.objects.filter(
            vendor_order__vendor=vendor,
            vendor_order__status__in=REVENUE_STATUSES,
        )
        .annotate(line_total=Coalesce(
            F("unit_price") * F("quantity"),
            0,
            output_field=DecimalField(max_digits=14, decimal_places=2),
        ))
    )


def daily_revenue(vendor, start: date, end: date):
    rows = (
        _base_items(vendor)
        .filter(vendor_order__order__created_at__date__gte=start)
        .filter(vendor_order__order__created_at__date__lte=end)
        .annotate(day=TruncDate("vendor_order__order__created_at"))
        .values("day")
        .annotate(total=Sum("line_total"))
        .order_by("day")
    )
    return [{"day": r["day"].isoformat(), "total": float(r["total"] or 0)} for r in rows]


def monthly_revenue(vendor, months: int = 6):
    rows = (
        _base_items(vendor)
        .annotate(month=TruncMonth("vendor_order__order__created_at"))
        .values("month")
        .annotate(total=Sum("line_total"))
        .order_by("month")
    )
    rows = list(rows)[-months:]
    return [{"month": r["month"].strftime("%Y-%m"), "total": float(r["total"] or 0)} for r in rows]


def top_products(vendor, limit: int = 5):
    rows = (
        _base_items(vendor)
        .values("product__id", "product__name")
        .annotate(revenue=Sum("line_total"), units=Sum("quantity"))
        .order_by("-revenue")[:limit]
    )
    return [
        {
            "id": r["product__id"],
            "name": r["product__name"],
            "revenue": float(r["revenue"] or 0),
            "units": int(r["units"] or 0),
        }
        for r in rows
    ]


def status_breakdown(vendor):
    rows = (
        VendorOrder.objects.filter(vendor=vendor)
        .values("status")
        .annotate(count=Count("id"))
        .order_by("status")
    )
    counts = {r["status"]: r["count"] for r in rows}
    return [
        {"status": s, "label": label, "count": counts.get(s, 0)}
        for s, label in VendorOrder.Status.choices
    ]


def low_stock_products(vendor, limit: int = 10):
    return (
        vendor.products.filter(is_active=True)
        .filter(stock_quantity__lte=F("low_stock_threshold"))
        .order_by("stock_quantity")[:limit]
    )
