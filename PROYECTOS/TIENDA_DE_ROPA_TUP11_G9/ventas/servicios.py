from django.core.exceptions import ValidationError
from django.db import transaction

from productos.models import Producto
from .models import Venta


@transaction.atomic
def registrar_venta(cliente, producto, cantidad, fecha=None):
    """Registra una venta y descuenta el stock del producto.

    Si algo falla, lanza ValidationError y no se guarda nada
    (ni la venta ni el cambio de stock).
    """
    if cantidad is None or cantidad <= 0:
        raise ValidationError("La cantidad debe ser mayor que cero.")

    producto = Producto.objects.select_for_update().get(pk=producto.pk)

    if not getattr(cliente, "activo", True):
        raise ValidationError("El cliente está dado de baja.")
    if not getattr(producto, "activo", True):
        raise ValidationError("El producto está dado de baja.")

    if producto.stock < cantidad:
        raise ValidationError(f"No hay stock suficiente (quedan {producto.stock}).")

    venta = Venta(cliente=cliente, producto=producto, cantidad=cantidad)
    if fecha:
        venta.fecha = fecha
    venta.full_clean()  # corre los validadores de campo y el clean() del modelo

    producto.stock -= cantidad
    producto.save(update_fields=["stock"])
    venta.save()
    return venta