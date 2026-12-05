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


def validar_entrada(codigo):
    """
    Reglas:
    - El código tiene que existir.
    - La entrada se usa una sola vez: al validarla queda marcada con la fecha de uso.
    """
    codigo = (codigo or '').strip().upper()

    with transaction.atomic():
        try:
            ticket = Ticket.objects.select_for_update().get(codigo=codigo)
        except Ticket.DoesNotExist:
            raise ValidationError('El código no existe.', code='codigo_inexistente')

        if ticket.usado:
            fecha = timezone.localtime(ticket.fecha_uso).strftime('%d/%m/%Y %H:%M')
            raise ValidationError(
                f'La entrada ya fue usada el {fecha}.',
                code='entrada_usada',
            )

        ticket.usado = True
        ticket.fecha_uso = timezone.now()
        ticket.save(update_fields=['usado', 'fecha_uso'])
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
