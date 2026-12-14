from decimal import Decimal, InvalidOperation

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