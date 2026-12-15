from django.core.exceptions import ValidationError
from django.db import transaction

from medicamentos.models import Medicamento

from .models import MovimientoStock


@transaction.atomic
def registrar_entrada(medicamento, cantidad, proveedor):
    """Regla: una entrada suma stock y queda registrada con su proveedor."""
    medicamento = Medicamento.objects.select_for_update().get(pk=medicamento.pk)

    movimiento = MovimientoStock(
        medicamento=medicamento,
        proveedor=proveedor,
        tipo=MovimientoStock.Tipo.ENTRADA,
        cantidad=cantidad,
    )
    movimiento.full_clean()

    medicamento.stock += cantidad
    medicamento.save(update_fields=["stock"])
    movimiento.save()
    return movimiento


@transaction.atomic
def registrar_salida(medicamento, cantidad):
    """Regla: una salida nunca puede dejar el stock negativo.
    Devuelve el movimiento y si el medicamento quedó por debajo del mínimo."""
    medicamento = Medicamento.objects.select_for_update().get(pk=medicamento.pk)

    movimiento = MovimientoStock(
        medicamento=medicamento,
        tipo=MovimientoStock.Tipo.SALIDA,
        cantidad=cantidad,
    )
    movimiento.full_clean()

    if cantidad > medicamento.stock:
        raise ValidationError(
            f"Stock insuficiente: hay {medicamento.stock} unidades "
            f"y se pidieron {cantidad}."
        )

    medicamento.stock -= cantidad
    medicamento.save(update_fields=["stock"])
    movimiento.save()
    return movimiento, medicamento.stock_bajo