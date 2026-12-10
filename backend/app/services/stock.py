"""Stock helpers."""

from django.db import transaction

from app.models import Product, StockMovement


@transaction.atomic
def adjust_stock(product_id: int, delta: int, reason: str, user, note: str = "") -> Product:
    product = Product.objects.select_for_update().get(pk=product_id)
    new_quantity = product.stock_quantity + delta
    if new_quantity < 0:
        raise ValueError("Stock cannot become negative.")
    product.stock_quantity = new_quantity
    product.save(update_fields=["stock_quantity", "updated_at"])
    StockMovement.objects.create(
        product=product,
        quantity_delta=delta,
        reason=reason,
        note=note,
        created_by=user if getattr(user, "is_authenticated", False) else None,
    )
    return product
