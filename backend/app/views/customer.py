"""Customer HTML views: cart, checkout, orders, review submission."""

from decimal import Decimal

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from app.decorators import require_role_html
from app.forms import ReviewForm
from app.models import Cart, Order, OrderItem
from app.services.checkout import CheckoutError, checkout


def _cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


@require_role_html("customer")
def cart_view(request):
    cart = _cart(request.user)
    items = cart.items.select_related("product__vendor", "product__category")
    total = sum((item.line_total for item in items), start=Decimal("0.00"))
    return render(request, "customer/cart.html", {
        "cart": cart,
        "items": items,
        "total": total,
    })


@require_role_html("customer")
@require_http_methods(["GET", "POST"])
def checkout_view(request):
    cart = _cart(request.user)
    items = cart.items.select_related("product__vendor", "product__category")
    if not items:
        messages.warning(request, "Your cart is empty.")
        return redirect("catalog")

    total = sum((item.line_total for item in items), start=Decimal("0.00"))
    if request.method == "POST":
        shipping_address = request.POST.get("shipping_address", "").strip()
        if not shipping_address:
            messages.error(request, "Please provide a shipping address.")
            return render(
                request,
                "customer/checkout.html",
                {"cart": cart, "items": items, "total": total},
                status=400,
            )
        try:
            order = checkout(
                cart,
                request.user,
                shipping_address,
            )
        except CheckoutError as exc:
            messages.error(request, str(exc))
            return redirect("cart")
        messages.success(request, f"Order {order.reference} placed!")
        return redirect("order_detail", reference=order.reference)

    return render(request, "customer/checkout.html", {
        "cart": cart,
        "items": items,
        "total": total,
    })


@require_role_html("customer")
def order_list(request):
    orders = (
        Order.objects.filter(customer=request.user)
        .prefetch_related("vendor_orders__vendor")
        .order_by("-created_at")
    )
    return render(request, "customer/order_list.html", {"orders": orders})


@require_role_html("customer")
def order_detail(request, reference):
    order = get_object_or_404(
        Order.objects.filter(customer=request.user)
        .prefetch_related("vendor_orders__items__product", "vendor_orders__vendor"),
        reference=reference,
    )
    return render(request, "customer/order_detail.html", {"order": order})


@require_role_html("customer")
@require_POST
def submit_review(request, item_id):
    item = get_object_or_404(
        OrderItem.objects.select_related("product", "vendor_order__order"),
        pk=item_id,
        vendor_order__order__customer=request.user,
    )
    if hasattr(item, "review"):
        messages.warning(request, "You already reviewed this item.")
        return redirect("order_detail", reference=item.vendor_order.order.reference)

    form = ReviewForm(request.POST)
    if form.is_valid():
        review = form.save(commit=False)
        review.order_item = item
        review.customer = request.user
        review.product = item.product
        review.save()
        messages.success(request, "Thanks for your review!")
    else:
        messages.error(request, "Please give a rating between 1 and 5.")
    return redirect("order_detail", reference=item.vendor_order.order.reference)
