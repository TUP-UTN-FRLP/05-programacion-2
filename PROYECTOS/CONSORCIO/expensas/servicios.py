from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Exists, OuterRef, Q, Sum
from django.utils import timezone

from consorcio.permisos import puede_pagar_en_el_portal
from unidades.models import Unidad

from .models import CuponPago, Expensa, generar_codigo_cupon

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


@transaction.atomic
def eliminar_expensa(expensa):
    """
    Una expensa impaga solo puede tener cupones pendientes o anulados (nunca uno
    pagado): se borran antes, porque CuponPago.expensa es PROTECT.
    """
    validar_modificable(expensa)
    expensa.cupones.all().delete()
    expensa.delete()


@transaction.atomic
def actualizar_expensa(expensa):
    """
    Guarda los cambios de una expensa impaga. Sus cupones pendientes se anulan:
    llevan copiado el monto y el período viejos.
    """
    validar_modificable(expensa)
    expensa.save()
    anular_cupones_pendientes(expensa)
    return expensa


def crear_expensa(unidad, mes, anio, monto):
    validar_periodo_libre(unidad, mes, anio)
    expensa = Expensa(unidad=unidad, mes=mes, anio=anio, monto=monto)
    expensa.full_clean()
    expensa.save()
    return expensa


@transaction.atomic
def registrar_pago(expensa):
    """
    Regla: una expensa no se puede pagar dos veces. Es el ÚNICO camino del pago
    (administración, admin de Django y cupones): al pagarse, los cupones que
    quedaban pendientes se anulan, así nadie paga dos veces la misma expensa.
    """
    if expensa.pagada:
        raise ValidationError('La expensa ya está pagada.')
    expensa.registrar_pago()
    anular_cupones_pendientes(expensa)
    return expensa


# ---------------------------------------------------------------------------
# Cupones de pago (simulados)
# ---------------------------------------------------------------------------

def anular_cupones_pendientes(expensa):
    return expensa.cupones.filter(estado=CuponPago.Estado.PENDIENTE).update(
        estado=CuponPago.Estado.ANULADO
    )


def codigo_de_cupon_libre():
    """Hay 10^10 códigos: repetir es casi imposible, pero si pasa se sortea otro."""
    while True:
        codigo = generar_codigo_cupon()
        if not CuponPago.objects.filter(codigo=codigo).exists():
            return codigo


@transaction.atomic
def generar_cupon(expensa, usuario):
    """
    Devuelve el cupón para pagar la expensa: el pendiente y vigente si ya hay uno
    (apretar dos veces no genera dos); si el pendiente venció, lo anula y crea otro.
    """
    if not puede_pagar_en_el_portal(usuario, expensa):
        raise PermissionDenied('No podés pagar expensas de esta unidad.')
    if expensa.pagada:
        raise ValidationError('La expensa ya está pagada: no hace falta un cupón.')
    pendiente = expensa.cupones.select_for_update().filter(estado=CuponPago.Estado.PENDIENTE).first()
    if pendiente is not None:
        if pendiente.vigente:
            return pendiente
        pendiente.estado = CuponPago.Estado.ANULADO
        pendiente.save(update_fields=['estado'])
    return CuponPago.objects.create(
        expensa=expensa, monto=expensa.monto, generado_por=usuario, codigo=codigo_de_cupon_libre(),
    )


@transaction.atomic
def pagar_cupon(cupon, usuario):
    """
    Pago simulado: marca el cupón pagado y registra el pago de la expensa con la
    fecha de hoy (vía registrar_pago). Si algo falla, no queda ninguno de los dos.
    """
    # select_for_update: un doble clic en "Pagar" no paga dos veces; el segundo
    # request espera y encuentra el cupón ya pagado.
    cupon = CuponPago.objects.select_for_update().select_related('expensa').get(pk=cupon.pk)
    if not puede_pagar_en_el_portal(usuario, cupon.expensa):
        raise PermissionDenied('No podés pagar expensas de esta unidad.')
    if cupon.estado == CuponPago.Estado.PAGADO:
        raise ValidationError('Este cupón ya fue pagado.')
    if cupon.estado == CuponPago.Estado.ANULADO:
        raise ValidationError('Este cupón fue anulado. Generá uno nuevo desde la expensa.')
    if cupon.vencido:
        raise ValidationError('El cupón venció. Generá uno nuevo desde la expensa.')

    # Primero el cupón (deja de estar pendiente) y después la expensa: así
    # registrar_pago anula los pendientes sin tocar a este.
    cupon.estado = CuponPago.Estado.PAGADO
    cupon.pagado_en = timezone.now()
    cupon.pagado_por = usuario
    cupon.save(update_fields=['estado', 'pagado_en', 'pagado_por'])
    registrar_pago(cupon.expensa)
    return cupon


def con_cupon_vigente(expensas):
    """Marca cada expensa con `tiene_cupon_vigente` (para el badge de Mis expensas)."""
    vigentes = CuponPago.objects.filter(
        expensa=OuterRef('pk'), estado=CuponPago.Estado.PENDIENTE, vence__gt=timezone.now(),
    )
    return expensas.annotate(tiene_cupon_vigente=Exists(vigentes))


def nombre_de_usuario(usuario):
    """Cómo mostrar quién generó o pagó un cupón: su nombre según el rol."""
    if usuario is None:
        return '—'
    propietario = getattr(usuario, 'propietario', None)
    if propietario is not None:
        return propietario.nombre
    inquilino = usuario.inquilinos.order_by('-fecha_alta', '-pk').first()
    if inquilino is not None:
        return inquilino.nombre
    return usuario.get_full_name() or usuario.username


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
