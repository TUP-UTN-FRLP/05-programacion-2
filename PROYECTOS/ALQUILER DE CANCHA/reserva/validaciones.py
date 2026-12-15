from datetime import time

from django.core.exceptions import ValidationError
from django.utils import timezone


def validar_reserva(reserva):
    hora_apertura = time(10, 0)
    hora_cierre = time(22, 0)

    if reserva.fecha and reserva.fecha < timezone.localdate():
        raise ValidationError({
            "fecha": "No se pueden realizar reservas en fechas pasadas."
        })

    if reserva.hora_inicio and reserva.hora_inicio < hora_apertura:
        raise ValidationError({
            "hora_inicio": "La hora de inicio no puede ser anterior a las 10:00."
        })

    if reserva.hora_fin and reserva.hora_fin > hora_cierre:
        raise ValidationError({
            "hora_fin": "La hora de finalización no puede superar las 22:00."
        })

    if (
        reserva.hora_inicio
        and reserva.hora_fin
        and reserva.hora_fin <= reserva.hora_inicio
    ):
        raise ValidationError({
            "hora_fin": "La hora de finalización debe ser mayor que la hora de inicio."
        })

    if (
        reserva.cancha_id
        and reserva.fecha
        and reserva.hora_inicio
        and reserva.hora_fin
    ):
        reservas_solapadas = reserva.__class__.objects.filter(
            cancha=reserva.cancha,
            fecha=reserva.fecha,
            estado__in=[
                reserva.Estado.PENDIENTE,
                reserva.Estado.CONFIRMADA,
            ],
            hora_inicio__lt=reserva.hora_fin,
            hora_fin__gt=reserva.hora_inicio,
        )

        if reserva.pk:
            reservas_solapadas = reservas_solapadas.exclude(pk=reserva.pk)

        if reservas_solapadas.exists():
            raise ValidationError("La cancha ya tiene una reserva en ese horario.")
