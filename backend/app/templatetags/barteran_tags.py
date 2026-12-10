"""Template filters used across Barteran."""

from decimal import Decimal, InvalidOperation

from django import template
from django.conf import settings

register = template.Library()


@register.filter(name="money")
def money(value) -> str:
    try:
        amount = Decimal(value)
    except (TypeError, InvalidOperation):
        return f"{settings.CURRENCY_CODE} 0.00"
    return f"{settings.CURRENCY_CODE} {amount:,.2f}"


@register.filter(name="stars")
def stars(rating) -> str:
    try:
        n = int(round(float(rating)))
    except (TypeError, ValueError):
        return "\u2014"
    n = max(0, min(5, n))
    return "\u2605" * n + "\u2606" * (5 - n)
