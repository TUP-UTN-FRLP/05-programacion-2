from django.core.exceptions import ValidationError
from django.db import transaction

from productos.models import Producto
from .models import Venta


@transaction.atomic
def registrar_venta(cliente, producto, cantidad, fecha=None):
    """Registra una venta y descuenta el stock. Si algo falla no se guarda nada."""
    if cantidad is None or cantidad <= 0:
        raise ValidationError("La cantidad debe ser mayor que cero.")

    producto = Producto.objects.select_for_update().get(pk=producto.pk)
    if producto.stock < cantidad:
        raise ValidationError(f"No hay stock suficiente (quedan {producto.stock}).")

    venta = Venta(cliente=cliente, producto=producto, cantidad=cantidad)
    if fecha:
        venta.fecha = fecha
    venta.full_clean()

    producto.stock -= cantidad
    producto.save(update_fields=["stock"])
    venta.save()
    return venta


@transaction.atomic
def modificar_venta(venta, cliente, producto, cantidad, fecha=None):
    """Modifica una venta: devuelve el stock viejo y descuenta el nuevo."""
    if cantidad is None or cantidad <= 0:
        raise ValidationError("La cantidad debe ser mayor que cero.")

    # Se lee la venta original de la base: el formulario ya cambió la de memoria.
    original = Venta.objects.select_for_update().get(pk=venta.pk)

    ids = sorted({original.producto_id, producto.pk})
    productos = {p.pk: p for p in Producto.objects.select_for_update().filter(pk__in=ids)}

    productos[original.producto_id].stock += original.cantidad  # devuelve lo vendido
    nuevo = productos[producto.pk]
    if nuevo.stock < cantidad:
        raise ValidationError(f"No hay stock suficiente (quedan {nuevo.stock}).")
    nuevo.stock -= cantidad

    original.cliente = cliente
    original.producto = nuevo
    original.cantidad = cantidad
    original.fecha = fecha or original.fecha
    original.full_clean()

    for p in productos.values():
        p.save(update_fields=["stock"])
    original.save()
    return original


@transaction.atomic
def eliminar_venta(venta):
    """Borra la venta y devuelve las unidades al stock."""
    venta = Venta.objects.select_for_update().get(pk=venta.pk)
    producto = Producto.objects.select_for_update().get(pk=venta.producto_id)
    producto.stock += venta.cantidad
    producto.save(update_fields=["stock"])
    venta.delete()
