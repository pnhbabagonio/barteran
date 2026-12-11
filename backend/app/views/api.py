"""JSON API endpoints."""

import json
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from django.db.models import Avg, Count, Q
from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from app.decorators import require_role
from app.models import (
    Cart, CartItem, Category, Order, Product, VendorOrder, VendorProfile,
)
from app.services import export, reporting
from app.services.checkout import CheckoutError, cancel_vendor_order


def _error(message: str, status: int = 400) -> JsonResponse:
    return JsonResponse({"error": {"message": message, "code": status}}, status=status)


def _product_dict(p) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "slug": p.slug,
        "price": str(p.price),
        "category": p.category.name,
        "vendor": p.vendor.company_name,
        "stock": p.stock_quantity,
        "avg_rating": round(float(p.avg_rating), 2) if p.avg_rating else None,
        "review_count": p.review_count,
    }


@require_GET
def catalog_filter(request):
    qs = (
        Product.objects.filter(is_active=True)
        .select_related("category", "vendor")
        .annotate(avg_rating=Avg("reviews__rating"), review_count=Count("reviews"))
        .order_by("name")
    )

    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(category__name__icontains=q)
            | Q(vendor__company_name__icontains=q)
        )

    category_slug = (request.GET.get("category") or "").strip()
    if category_slug:
        qs = qs.filter(category__slug=category_slug)

    try:
        min_price = Decimal(request.GET["min_price"])
        qs = qs.filter(price__gte=min_price)
    except (KeyError, InvalidOperation):
        pass
    try:
        max_price = Decimal(request.GET["max_price"])
        qs = qs.filter(price__lte=max_price)
    except (KeyError, InvalidOperation):
        pass

    try:
        min_rating = float(request.GET["min_rating"])
        if min_rating > 0:
            qs = qs.filter(avg_rating__gte=min_rating)
    except (KeyError, ValueError):
        pass

    try:
        page = int(request.GET.get("page", "1"))
        if page < 1:
            raise ValueError
    except ValueError:
        return _error("Invalid page number.", 400)

    page_size = 12
    total = qs.count()
    offset = (page - 1) * page_size
    items = qs[offset:offset + page_size]

    return JsonResponse({
        "items": [_product_dict(p) for p in items],
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": offset + page_size < total,
    })


@require_GET
def catalog_categories(request):
    categories = Category.objects.order_by("name").values("slug", "name")
    return JsonResponse({"items": list(categories)})


def _get_cart(user) -> Cart:
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def _cart_summary(cart: Cart) -> dict:
    items = list(cart.items.select_related("product"))
    total = sum((item.line_total for item in items), start=Decimal("0.00"))
    return {
        "count": sum(item.quantity for item in items),
        "total": str(total),
        "items": [
            {
                "id": item.id,
                "product_id": item.product_id,
                "name": item.product.name,
                "quantity": item.quantity,
                "unit_price": str(item.product.price),
                "line_total": str(item.line_total),
            }
            for item in items
        ],
    }


def _read_json(request):
    try:
        return json.loads(request.body or b"{}")
    except (ValueError, TypeError):
        return None


@require_role("customer")
@require_POST
def cart_add(request):
    data = _read_json(request)
    if data is None:
        return _error("Invalid JSON.", 400)
    try:
        product_id = int(data["product_id"])
        quantity = int(data.get("quantity", 1))
        if quantity < 1:
            raise ValueError
    except (KeyError, ValueError, TypeError):
        return _error("product_id and a positive quantity are required.", 400)

    product = get_object_or_404(Product, pk=product_id, is_active=True)
    if product.stock_quantity < quantity:
        return _error(f"Only {product.stock_quantity} available.", 400)

    cart = _get_cart(request.user)
    item, created = CartItem.objects.get_or_create(
        cart=cart, product=product, defaults={"quantity": quantity},
    )
    if not created:
        item.quantity += quantity
        if item.quantity > product.stock_quantity:
            return _error(f"Only {product.stock_quantity} available.", 400)
        item.save(update_fields=["quantity"])

    return JsonResponse({"message": "Added to cart.", "summary": _cart_summary(cart)})


@require_role("customer")
@require_POST
def cart_update(request):
    data = _read_json(request)
    if data is None:
        return _error("Invalid JSON.", 400)
    try:
        item_id = int(data["item_id"])
        quantity = int(data["quantity"])
        if quantity < 0:
            raise ValueError
    except (KeyError, ValueError, TypeError):
        return _error("item_id and non-negative quantity required.", 400)

    cart = _get_cart(request.user)
    item = get_object_or_404(CartItem, pk=item_id, cart=cart)

    if quantity == 0:
        item.delete()
        return JsonResponse({"message": "Removed.", "summary": _cart_summary(cart)})

    if quantity > item.product.stock_quantity:
        return _error(f"Only {item.product.stock_quantity} available.", 400)

    item.quantity = quantity
    item.save(update_fields=["quantity"])
    return JsonResponse({"message": "Updated.", "summary": _cart_summary(cart)})


@require_role("customer")
@require_POST
def cart_remove(request):
    data = _read_json(request)
    if data is None:
        return _error("Invalid JSON.", 400)
    try:
        item_id = int(data["item_id"])
    except (KeyError, ValueError, TypeError):
        return _error("item_id is required.", 400)

    cart = _get_cart(request.user)
    CartItem.objects.filter(pk=item_id, cart=cart).delete()
    return JsonResponse({"message": "Removed.", "summary": _cart_summary(cart)})


@require_role("customer")
@require_GET
def cart_summary(request):
    cart = _get_cart(request.user)
    return JsonResponse({"summary": _cart_summary(cart)})


@require_role("vendor")
@require_POST
def vendor_product_delete(request, pk):
    vendor = get_object_or_404(VendorProfile, user=request.user)
    product = get_object_or_404(Product, pk=pk, vendor=vendor)
    product.is_active = False
    product.save(update_fields=["is_active", "updated_at"])
    return JsonResponse({"message": "Product deactivated."})


ALLOWED_TRANSITIONS = {
    VendorOrder.Status.PENDING: {VendorOrder.Status.CONFIRMED, VendorOrder.Status.CANCELLED},
    VendorOrder.Status.CONFIRMED: {VendorOrder.Status.PACKED, VendorOrder.Status.CANCELLED},
    VendorOrder.Status.PACKED: {VendorOrder.Status.SHIPPED, VendorOrder.Status.CANCELLED},
    VendorOrder.Status.SHIPPED: {VendorOrder.Status.DELIVERED},
    VendorOrder.Status.DELIVERED: set(),
    VendorOrder.Status.CANCELLED: set(),
}


@require_role("vendor")
@require_POST
def vendor_order_status(request, pk):
    vendor = get_object_or_404(VendorProfile, user=request.user)
    vendor_order = get_object_or_404(VendorOrder, pk=pk, vendor=vendor)
    data = _read_json(request)
    if data is None:
        return _error("Invalid JSON.", 400)
    new_status = data.get("status")
    if new_status not in VendorOrder.Status.values:
        return _error("Unknown status.", 400)

    current = vendor_order.status
    if new_status not in ALLOWED_TRANSITIONS.get(current, set()):
        return _error(f"Cannot transition from {current} to {new_status}.", 400)

    if new_status == VendorOrder.Status.CANCELLED:
        try:
            cancel_vendor_order(vendor_order, reason="Cancelled by vendor")
        except CheckoutError as exc:
            return _error(str(exc), 400)
    else:
        vendor_order.status = new_status
        vendor_order.save(update_fields=["status", "updated_at"])
        if new_status == VendorOrder.Status.DELIVERED:
            order = vendor_order.order
            has_open = order.vendor_orders.exclude(
                status__in=[VendorOrder.Status.DELIVERED, VendorOrder.Status.CANCELLED]
            ).exists()
            if not has_open:
                order.status = Order.Status.COMPLETED
                order.save(update_fields=["status", "updated_at"])

    return JsonResponse({"message": "Updated.", "status": vendor_order.status})


def _date_range(request):
    today = date.today()
    try:
        start = date.fromisoformat(request.GET.get("start", "")) if request.GET.get("start") else today - timedelta(days=29)
        end = date.fromisoformat(request.GET.get("end", "")) if request.GET.get("end") else today
    except ValueError:
        start, end = today - timedelta(days=29), today
    if end < start:
        start, end = end, start
    return start, end


@require_role("vendor")
@require_GET
def dashboard_daily(request):
    vendor = get_object_or_404(VendorProfile, user=request.user)
    start, end = _date_range(request)
    return JsonResponse({"data": reporting.daily_revenue(vendor, start, end)})


@require_role("vendor")
@require_GET
def dashboard_monthly(request):
    vendor = get_object_or_404(VendorProfile, user=request.user)
    return JsonResponse({"data": reporting.monthly_revenue(vendor, months=6)})


@require_role("vendor")
@require_GET
def dashboard_top(request):
    vendor = get_object_or_404(VendorProfile, user=request.user)
    return JsonResponse({"data": reporting.top_products(vendor, limit=5)})


@require_role("vendor")
@require_GET
def dashboard_status(request):
    vendor = get_object_or_404(VendorProfile, user=request.user)
    return JsonResponse({"data": reporting.status_breakdown(vendor)})


# ---------------------------------------------------------------------------
# CSV export (extra credit)
# ---------------------------------------------------------------------------

def _csv_response(generator, filename: str) -> StreamingHttpResponse:
    resp = StreamingHttpResponse(generator, content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


@require_role("vendor")
@require_GET
def vendor_orders_export(request):
    vendor = get_object_or_404(VendorProfile, user=request.user)
    ts = timezone.now().strftime("%Y%m%d-%H%M%S")
    return _csv_response(
        export.vendor_orders_csv(vendor),
        f"barteran-orders-{vendor.slug}-{ts}.csv",
    )


@require_role("vendor")
@require_GET
def vendor_products_export(request):
    vendor = get_object_or_404(VendorProfile, user=request.user)
    ts = timezone.now().strftime("%Y%m%d-%H%M%S")
    return _csv_response(
        export.vendor_products_csv(vendor),
        f"barteran-products-{vendor.slug}-{ts}.csv",
    )


@require_GET
def admin_orders_export(request):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return _error("Administrator access required.", 403)
    ts = timezone.now().strftime("%Y%m%d-%H%M%S")
    return _csv_response(
        export.admin_orders_csv(),
        f"barteran-all-orders-{ts}.csv",
    )
