from django.core.exceptions import ValidationError
from django.db.models import Sum

from .models import Expensa


def crear_expensa(unidad, mes, anio, monto):
    """Regla: una unidad no puede tener dos expensas del mismo período."""
    if Expensa.objects.filter(unidad=unidad, mes=mes, anio=anio).exists():
        raise ValidationError(
            f'La unidad {unidad} ya tiene una expensa para {mes:02d}/{anio}.'
        )
    expensa = Expensa(unidad=unidad, mes=mes, anio=anio, monto=monto)
    expensa.full_clean()
    expensa.save()
    return expensa


def registrar_pago(expensa):
    """Regla: una expensa no se puede pagar dos veces."""
    if expensa.pagada:
        raise ValidationError('La expensa ya está pagada.')
    expensa.registrar_pago()
    return expensa


def deuda_de_unidad(unidad):
    """Suma de las expensas impagas de una unidad."""
    total = unidad.expensas.filter(pagada=False).aggregate(total=Sum('monto'))['total']
    return total or 0