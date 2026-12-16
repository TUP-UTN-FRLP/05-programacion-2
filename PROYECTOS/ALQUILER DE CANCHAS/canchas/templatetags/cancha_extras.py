from decimal import Decimal, InvalidOperation

from django import template


register = template.Library()


@register.filter
def ars(value):
    """Muestra importes con el formato monetario habitual de Argentina."""
    try:
        amount = Decimal(value).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return value
    formatted = f"{amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"$ {formatted}"
