from datetime import time

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from canchas.models import Cancha, Reserva

HORA_APERTURA = time(8, 0)
HORA_CIERRE = time(23, 0)
ESTADOS_OCUPADOS = (Reserva.Estado.PENDIENTE, Reserva.Estado.CONFIRMADA)


def crear_reserva(*, cancha, usuario, fecha, hora_inicio, hora_fin, estado=Reserva.Estado.PENDIENTE):
    """Crea una reserva comprobando nuevamente disponibilidad bajo bloqueo."""
    if cancha.estado != Cancha.Estado.HABILITADA:
        raise ValidationError('La cancha seleccionada no está habilitada.')
    if hora_inicio >= hora_fin or hora_inicio < HORA_APERTURA or hora_fin > HORA_CIERRE:
        raise ValidationError('El horario debe estar entre las 08:00 y las 23:00.')

    try:
        with transaction.atomic():
            # Serializa las altas por cancha, incluso cuando no hay turnos todavía.
            Cancha.objects.select_for_update().get(pk=cancha.pk)
            if Reserva.objects.filter(
                cancha=cancha, fecha=fecha, estado__in=ESTADOS_OCUPADOS,
                hora_inicio__lt=hora_fin, hora_fin__gt=hora_inicio,
            ).exists():
                raise ValidationError('Ese horario ya está reservado para la cancha seleccionada.')
            reserva = Reserva(
                cancha=cancha, usuario=usuario, cliente=str(usuario), fecha=fecha,
                hora_inicio=hora_inicio, hora_fin=hora_fin, estado=estado,
            )
            reserva.save()
            return reserva
    except IntegrityError as exc:
        raise ValidationError('Ese horario acaba de ser reservado. Elegí otro turno.') from exc


def confirmar_reserva(*, reserva_id):
    """Confirma una solicitud pendiente conservando la comprobación de solapamientos."""
    with transaction.atomic():
        reserva = Reserva.objects.select_for_update().select_related('cancha').get(pk=reserva_id)
        if reserva.estado != Reserva.Estado.PENDIENTE:
            raise ValidationError('Solo se pueden confirmar reservas pendientes.')
        conflicto = Reserva.objects.filter(
            cancha=reserva.cancha, fecha=reserva.fecha, estado__in=ESTADOS_OCUPADOS,
            hora_inicio__lt=reserva.hora_fin, hora_fin__gt=reserva.hora_inicio,
        ).exclude(pk=reserva.pk).exists()
        if conflicto:
            raise ValidationError('El horario ya no está disponible para confirmar esta reserva.')
        reserva.estado = Reserva.Estado.CONFIRMADA
        reserva.save(update_fields=['estado'])
        return reserva
