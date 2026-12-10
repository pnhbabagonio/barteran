"""Transactional checkout with row-level locking."""

from decimal import Decimal

from django.db import transaction

from app.models import (
    CartItem, Order, OrderItem, Payment, Product, StockMovement, VendorOrder,
)


class CheckoutError(Exception):
    """Raised when checkout cannot complete (empty cart, out of stock, ...)."""


@transaction.atomic
def checkout(cart, customer, shipping_address: str = "") -> Order:
    cart_items = list(
        CartItem.objects.select_for_update()
        .select_related("product__vendor")
        .filter(cart=cart)
    )
    if not cart_items:
        raise CheckoutError("Your cart is empty.")

    product_ids = sorted({ci.product_id for ci in cart_items})
    locked_products = {
        p.id: p
        for p in Product.objects.select_for_update()
        .filter(id__in=product_ids)
        .order_by("id")
    }

    problems = []
    for ci in cart_items:
        product = locked_products.get(ci.product_id)
        if product is None or not product.is_active:
            problems.append(f"{ci.product.name} is no longer available.")
            continue
        if product.stock_quantity < ci.quantity:
            problems.append(
                f"Only {product.stock_quantity} of {product.name} left in stock."
            )
    if problems:
        raise CheckoutError(" ".join(problems))

    order = Order.objects.create(
        customer=customer,
        status=Order.Status.PAID,
        shipping_address=shipping_address,
    )

    grouped = {}
    for ci in cart_items:
        product = locked_products[ci.product_id]
        grouped.setdefault(product.vendor_id, []).append(ci)

    order_total = Decimal("0.00")
    for vendor_id, items in grouped.items():
        vendor = locked_products[items[0].product_id].vendor
        vendor_order = VendorOrder.objects.create(
            order=order,
            vendor=vendor,
            status=VendorOrder.Status.PENDING,
        )
        subtotal = Decimal("0.00")
        for ci in items:
            product = locked_products[ci.product_id]
            line_total = product.price * ci.quantity
            OrderItem.objects.create(
                vendor_order=vendor_order,
                product=product,
                product_name=product.name,
                unit_price=product.price,
                quantity=ci.quantity,
            )
            subtotal += line_total

            product.stock_quantity -= ci.quantity
            product.save(update_fields=["stock_quantity", "updated_at"])
            StockMovement.objects.create(
                product=product,
                quantity_delta=-ci.quantity,
                reason=StockMovement.Reason.SALE,
                note=f"Order {order.reference}",
                created_by=customer,
            )

        vendor_order.subtotal = subtotal
        vendor_order.save(update_fields=["subtotal", "updated_at"])
        order_total += subtotal

    order.total = order_total
    order.save(update_fields=["total", "updated_at"])

    Payment.objects.create(
        order=order,
        amount=order_total,
        method="simulated",
        status=Payment.Status.SUCCEEDED,
        reference=f"SIM-{order.reference}",
    )

    CartItem.objects.filter(cart=cart).delete()
    return order


@transaction.atomic
def cancel_vendor_order(vendor_order: VendorOrder, reason: str = "") -> VendorOrder:
    cancellable = {
        VendorOrder.Status.PENDING,
        VendorOrder.Status.CONFIRMED,
        VendorOrder.Status.PACKED,
    }
    if vendor_order.status not in cancellable:
        raise CheckoutError("This order can no longer be cancelled.")

    items = list(vendor_order.items.select_related("product"))
    product_ids = sorted({i.product_id for i in items})
    locked = {
        p.id: p
        for p in Product.objects.select_for_update()
        .filter(id__in=product_ids)
        .order_by("id")
    }
    for item in items:
        product = locked[item.product_id]
        product.stock_quantity += item.quantity
        product.save(update_fields=["stock_quantity", "updated_at"])
        StockMovement.objects.create(
            product=product,
            quantity_delta=item.quantity,
            reason=StockMovement.Reason.CANCELLATION,
            note=reason or f"Cancelled {vendor_order.order.reference}",
            created_by=vendor_order.vendor.user,
        )

    vendor_order.status = VendorOrder.Status.CANCELLED
    vendor_order.save(update_fields=["status", "updated_at"])

    if not vendor_order.order.vendor_orders.exclude(
        status=VendorOrder.Status.CANCELLED
    ).exists():
        order = vendor_order.order
        order.status = Order.Status.CANCELLED
        order.save(update_fields=["status", "updated_at"])

    return vendor_order
