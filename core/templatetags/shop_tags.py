from decimal import Decimal

from django import template
from django.conf import settings

register = template.Library()


@register.filter
def money(value):
    """12500 -> '12 500 сом'; 99.5 -> '99,50 сом'."""
    try:
        value = Decimal(value)
    except Exception:
        return value
    if value == value.to_integral_value():
        text = f"{int(value):,}".replace(",", "\u00a0")
    else:
        text = f"{value:,.2f}".replace(",", "\u00a0").replace(".", ",")
    return f"{text}\u00a0{settings.SHOP_CURRENCY}"


@register.filter
def line_total(item):
    return item.price * item.quantity
