from decimal import Decimal, InvalidOperation
from datetime import datetime
from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone
from django.utils.formats import number_format
from canchas.models import Reserva
from .models import Pago

PENDIENTE = 'Pendiente'
PARCIAL = 'Parcialmente abonada'
ABONADA = 'Abonada'


def a_decimal(valor, nombre='El importe'):
    """Convierte un valor a Decimal o avisa con un error claro."""
    if isinstance(valor, bool):
        raise TypeError(f'{nombre} debe ser un número.')
    try:
        return Decimal(str(valor))
    except (InvalidOperation, ValueError):
        raise TypeError(f'{nombre} debe ser un número.')


def calcular_total_abonado(importes):
    """Suma los importes de los pagos vigentes."""
    return sum((a_decimal(importe) for importe in importes), Decimal('0'))


def calcular_saldo(importe_total, importes):
    """Lo que falta pagar de la reserva."""
    return a_decimal(importe_total, 'El importe total') - calcular_total_abonado(importes)


def calcular_estado_pago(importe_total, importes):
    """Pendiente, Parcialmente abonada o Abonada, según lo pagado."""
    abonado = calcular_total_abonado(importes)
    if abonado <= 0:
        return PENDIENTE
    if abonado < a_decimal(importe_total, 'El importe total'):
        return PARCIAL
    return ABONADA


def validar_importe(importe, saldo):
    """El importe tiene que ser mayor que 0 y no superar el saldo pendiente."""
    importe = a_decimal(importe)
    saldo = a_decimal(saldo, 'El saldo')
    if importe <= 0:
        raise ValueError('El importe debe ser mayor que 0.')
    if saldo <= 0:
        raise ValueError('La reserva ya está abonada.')
    if importe > saldo:
        raise ValueError(f'El importe no puede superar el saldo pendiente (${saldo}).')
    return importe

def importe_de_reserva(reserva):
    """Precio por hora de la cancha por la duración: el mismo cálculo que la agenda."""
    inicio = datetime.combine(reserva.fecha, reserva.hora_inicio)
    fin = datetime.combine(reserva.fecha, reserva.hora_fin)
    minutos = Decimal(int((fin - inicio).total_seconds() // 60))
    return (reserva.cancha.precio_hora * minutos / 60).quantize(Decimal('0.01'))


def importes_vigentes(reserva):
    """Los importes de los pagos que cuentan: los no anulados."""
    return reserva.pagos.filter(estado=Pago.Estado.VIGENTE).values_list('importe', flat=True)


def resumen_de_reserva(reserva):
    """Importe total, abonado, saldo y estado de pago de una reserva."""
    total = importe_de_reserva(reserva)
    importes = list(importes_vigentes(reserva))
    return {
        'total': total,
        'abonado': calcular_total_abonado(importes),
        'saldo': calcular_saldo(total, importes),
        'estado': calcular_estado_pago(total, importes),
    }


def registrar_pago(reserva, importe, medio_pago, usuario, fecha=None, observacion=''):
    """Valida el importe contra el saldo y guarda el pago."""
    with transaction.atomic():
        # Bloquea la reserva para que dos cobros simultáneos no superen el saldo.
        reserva = Reserva.objects.select_for_update().select_related('cancha').get(pk=reserva.pk)
        if reserva.estado == Reserva.Estado.CANCELADA:
            raise ValueError('No se pueden registrar pagos de una reserva cancelada.')
        saldo = calcular_saldo(importe_de_reserva(reserva), importes_vigentes(reserva))
        importe = validar_importe(importe, saldo)
        return Pago.objects.create(
            reserva=reserva,
            importe=importe,
            medio_pago=medio_pago,
            fecha=fecha or timezone.localdate(),
            observacion=observacion,
            registrado_por=usuario,
        )


def anular_pago(pago, motivo, usuario):
    """Marca el pago como anulado sin borrarlo, guardando quién, cuándo y por qué."""
    motivo = (motivo or '').strip()
    if not motivo:
        raise ValueError('Indicá el motivo de la anulación.')
    if pago.estado == Pago.Estado.ANULADO:
        raise ValueError('El pago ya estaba anulado.')
    pago.estado = Pago.Estado.ANULADO
    pago.motivo_anulacion = motivo
    pago.anulado_por = usuario
    pago.anulado_en = timezone.now()
    pago.save()
    return pago


def resumen_caja(fecha):
    """Lo cobrado en el día: total, total por medio de pago y anulados."""
    pagos_del_dia = Pago.objects.filter(fecha=fecha).select_related(
        'reserva', 'reserva__cancha', 'reserva__usuario', 'registrado_por'
    )
    vigentes = pagos_del_dia.filter(estado=Pago.Estado.VIGENTE)
    anulados = pagos_del_dia.filter(estado=Pago.Estado.ANULADO)

    totales = {
        fila['medio_pago']: fila
        for fila in vigentes.values('medio_pago').annotate(total=Sum('importe'), cantidad=Count('id'))
    }
    por_medio = [
        {
            'medio': etiqueta,
            'total': totales.get(valor, {}).get('total') or Decimal('0'),
            'cantidad': totales.get(valor, {}).get('cantidad', 0),
        }
        for valor, etiqueta in Pago.MedioPago.choices
    ]
    return {
        'fecha': fecha,
        'pagos': vigentes,
        'anulados': anulados,
        'total': vigentes.aggregate(total=Sum('importe'))['total'] or Decimal('0'),
        'cantidad': vigentes.count(),
        'por_medio': por_medio,
    }