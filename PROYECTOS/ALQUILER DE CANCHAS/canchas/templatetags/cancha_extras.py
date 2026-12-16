from decimal import Decimal, InvalidOperation

from django import template
from datetime import datetime, timedelta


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

@register.simple_tag
def reserva_en_hora(reservas, cancha_id, hora):
    for reserva in reservas:
        if reserva.cancha_id == cancha_id and reserva.hora_inicio <= hora < reserva.hora_fin:
            return reserva
    return None

@register.filter
def sumar_hora(hora):
    return (datetime.combine(datetime.today(), hora) + timedelta(hours=1)).time()

@register.filter
def duracion_horas(inicio, fin):
    return (datetime.combine(datetime.today(), fin) - datetime.combine(datetime.today(), inicio)).seconds // 3600

@register.simple_tag
def precio_reserva(precio_hora, inicio, fin):
    return precio_hora * duracion_horas(inicio, fin)
