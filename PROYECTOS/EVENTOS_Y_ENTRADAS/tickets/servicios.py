from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from eventos.models import Evento

from .models import Ticket


def _verificar_evento_no_pasado(evento):
    if evento.fecha < timezone.localdate():
        raise ValidationError('El evento ya pasó.', code='evento_pasado')


def vender_entrada(asistente, evento):
    """
    Reglas:
    - El evento no puede haber pasado.
    - El asistente no puede tener otra entrada para el mismo evento.
    - No se puede superar la capacidad del evento.
    """
    with transaction.atomic():
        evento = Evento.objects.select_for_update().get(pk=evento.pk)

        _verificar_evento_no_pasado(evento)

        if Ticket.objects.filter(asistente=asistente, evento=evento).exists():
            raise ValidationError(
                'El asistente ya tiene una entrada para este evento.',
                code='entrada_duplicada',
            )

        if evento.tickets.count() >= evento.capacidad:
            raise ValidationError('No quedan lugares disponibles.', code='sin_cupo')

        ticket = Ticket(asistente=asistente, evento=evento)
        ticket.full_clean()
        ticket.save()
        return ticket


def cancelar_entrada(ticket):
    """
    Reglas:
    - No se cancela una entrada ya usada.
    - No se cancela una entrada de un evento que ya pasó.

    La entrada se elimina, así libera el lugar y el asistente puede volver a comprarla.
    """
    with transaction.atomic():
        ticket = Ticket.objects.select_for_update().get(pk=ticket.pk)

        if ticket.usado:
            raise ValidationError(
                'No se puede cancelar una entrada ya usada.',
                code='cancelar_usada',
            )

        _verificar_evento_no_pasado(ticket.evento)

        ticket.delete()
