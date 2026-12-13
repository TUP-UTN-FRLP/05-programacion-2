from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from unidades.models import Unidad

from .models import Expensa

CENTAVO = Decimal('0.01')


MENSAJE_PAGADA = 'No se puede modificar una expensa pagada.'


def validar_periodo_libre(unidad, mes, anio, excluir_pk=None):
    """
    Regla: una unidad no puede tener dos expensas del mismo período.
    excluir_pk: al editar, la propia expensa no cuenta como duplicado.
    """
    expensas = Expensa.objects.filter(unidad=unidad, mes=mes, anio=anio)
    if excluir_pk is not None:
        expensas = expensas.exclude(pk=excluir_pk)
    if expensas.exists():
        raise ValidationError(
            f'La unidad {unidad} ya tiene una expensa para {mes:02d}/{anio}.'
        )


def validar_modificable(expensa):
    """Regla: una expensa pagada no se edita ni se elimina (el pago es definitivo)."""
    if expensa.pagada:
        raise ValidationError(MENSAJE_PAGADA)


def eliminar_expensa(expensa):
    validar_modificable(expensa)
    expensa.delete()


def crear_expensa(unidad, mes, anio, monto):
    validar_periodo_libre(unidad, mes, anio)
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
    return sumar_montos(unidad.expensas.filter(pagada=False))


def sumar_montos(expensas):
    """
    Suma los montos con 2 decimales siempre. SQLite devuelve la suma sin la escala
    del campo (850000 en vez de 850000.00) y en pantalla saldría sin centavos.
    """
    total = expensas.aggregate(total=Sum('monto'))['total'] or Decimal('0')
    return total.quantize(CENTAVO)


def expensas_de_unidades(unidades):
    """Las expensas de esas unidades (y solo esas). El portal le pasa unidades_visibles()."""
    return (
        Expensa.objects.filter(unidad__in=unidades)
        .select_related('unidad')
        .order_by('-anio', '-mes', 'unidad__piso', 'unidad__depto')
    )


def filtrar_por_estado(expensas, estado):
    """Filtro del listado: 'pagadas', 'impagas' o cualquier otra cosa = todas."""
    if estado == 'pagadas':
        return expensas.filter(pagada=True)
    if estado == 'impagas':
        return expensas.filter(pagada=False)
    return expensas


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


@dataclass
class ResumenGeneral:
    mes: int
    anio: int
    deuda_total: Decimal
    emitido_mes: Decimal
    cobrado_mes: Decimal
    porcentaje_cobrado: Decimal | None  # None si en el mes no se emitieron expensas
    cantidad_impagas: int
    unidades_al_dia: int
    total_unidades: int
    unidades_alquiladas: int            # con un inquilino activo
    impagas_antiguas: list


def resumen_general(hoy=None):
    """
    Indicadores del panel de inicio.
    - Cobranza del mes: por monto (no por cantidad), sobre las expensas del mes de `hoy`.
    - Unidad al día: no tiene ninguna expensa impaga, de ningún período.
    """
    hoy = hoy or timezone.localdate()
    impagas = Expensa.objects.filter(pagada=False)

    del_mes = Expensa.objects.filter(mes=hoy.month, anio=hoy.year).aggregate(
        emitido=Sum('monto'),
        cobrado=Sum('monto', filter=Q(pagada=True)),
    )
    emitido = (del_mes['emitido'] or Decimal('0')).quantize(CENTAVO)
    cobrado = (del_mes['cobrado'] or Decimal('0')).quantize(CENTAVO)
    porcentaje = (cobrado * 100 / emitido).quantize(Decimal('0.1')) if emitido else None

    total_unidades = Unidad.objects.count()
    unidades_con_deuda = impagas.values('unidad').distinct().count()

    return ResumenGeneral(
        mes=hoy.month,
        anio=hoy.year,
        deuda_total=sumar_montos(impagas),
        emitido_mes=emitido,
        cobrado_mes=cobrado,
        porcentaje_cobrado=porcentaje,
        cantidad_impagas=impagas.count(),
        unidades_al_dia=total_unidades - unidades_con_deuda,
        total_unidades=total_unidades,
        unidades_alquiladas=Unidad.objects.filter(inquilinos__activo=True).distinct().count(),
        impagas_antiguas=list(
            impagas.select_related('unidad__titular')
            .order_by('anio', 'mes', 'unidad__piso', 'unidad__depto')[:5]
        ),
    )
