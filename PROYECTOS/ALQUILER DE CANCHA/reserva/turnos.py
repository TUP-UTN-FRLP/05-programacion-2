from datetime import time

from .models import Reserva

HORA_APERTURA = time(10, 0)
HORA_CIERRE = time(22, 0)


def generar_turnos():
    """Turnos de una hora, en punta, dentro del horario de apertura."""
    return [time(hora, 0) for hora in range(HORA_APERTURA.hour, HORA_CIERRE.hour)]


def turnos_ocupados(cancha, fecha):
    if not cancha or not fecha:
        return set()
    return set(
        Reserva.objects.filter(
            cancha=cancha,
            fecha=fecha,
            estado__in=[Reserva.Estado.PENDIENTE, Reserva.Estado.CONFIRMADA],
        ).values_list("hora_inicio", flat=True)
    )
