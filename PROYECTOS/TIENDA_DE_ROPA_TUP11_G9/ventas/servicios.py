from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Venta


@transaction.atomic
def registrar_venta(cliente, producto, cantidad):
   
    if cantidad is None or cantidad <= 0:
        raise ValidationError("La cantidad debe ser mayor que cero.")

    
    if not producto.hay_stock(cantidad):
        raise ValidationError("No hay stock suficiente.")

    producto.descontar_stock(cantidad)
    return Venta.objects.create(cliente=cliente, producto=producto, cantidad=cantidad)
