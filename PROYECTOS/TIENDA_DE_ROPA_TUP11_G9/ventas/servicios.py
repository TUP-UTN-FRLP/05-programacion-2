from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Venta


@transaction.atomic
def registrar_venta(cliente, producto, cantidad):
    # Regla 2: la cantidad tiene que ser mayor que 0
    if cantidad is None or cantidad <= 0:
        raise ValidationError("La cantidad debe ser mayor que cero.")

    # Regla 1: no se puede dejar el stock negativo
    if not producto.hay_stock(cantidad):
        raise ValidationError("No hay stock suficiente.")

    producto.descontar_stock(cantidad)
    return Venta.objects.create(cliente=cliente, producto=producto, cantidad=cantidad)
