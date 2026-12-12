from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum

from unidades.models import Unidad

from .models import Expensa

CENTAVO = Decimal('0.01')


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


def calcular_monto(gasto_total, porcentaje):
    """Parte del gasto que le toca a una unidad, redondeada al centavo."""
    return (gasto_total * porcentaje / 100).quantize(CENTAVO, rounding=ROUND_HALF_UP)


@dataclass
class ResultadoGeneracion:
    creadas: list = field(default_factory=list)
    salteadas: list = field(default_factory=list)       # ya tenían expensa del período
    sin_porcentaje: list = field(default_factory=list)  # porcentaje 0: no se les cobra


@transaction.atomic
def generar_expensas_del_mes(mes, anio, gasto_total):
    """
    Regla: el gasto del edificio se prorratea entre las unidades según su porcentaje.
    Las unidades que ya tienen expensa de ese período se saltean (no se duplica ni se pisa).
    Si alguna expensa no pasa la validación, no se crea ninguna (transacción atómica).
    """
    if gasto_total <= 0:
        raise ValidationError('El gasto total debe ser mayor a cero.')

    resultado = ResultadoGeneracion()
    con_expensa = set(
        Expensa.objects.filter(mes=mes, anio=anio).values_list('unidad_id', flat=True)
    )
    for unidad in Unidad.objects.select_related('titular'):
        if unidad.pk in con_expensa:
            resultado.salteadas.append(unidad)
            continue
        monto = calcular_monto(gasto_total, unidad.porcentaje)
        if monto <= 0:
            resultado.sin_porcentaje.append(unidad)
            continue
        resultado.creadas.append(crear_expensa(unidad, mes, anio, monto))
    return resultado
