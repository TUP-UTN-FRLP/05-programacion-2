from django.db import models

from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import time

class Reserva(models.Model):

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        CONFIRMADA = "confirmada", "Confirmada"
        CANCELADA = "cancelada", "Cancelada"
        COMPLETADA = "completada", "Completada"

    cliente = models.ForeignKey(
        "cliente.Cliente",
        on_delete=models.CASCADE,
        related_name="reservas",
    )
    cancha = models.ForeignKey(
        "cancha.Cancha",
        on_delete=models.CASCADE,
        related_name="reservas",
    )
    fecha = models.DateField()
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()

    estado = models.CharField(
        max_length=20,
        choices=Estado.choices,
        default=Estado.PENDIENTE,
    )

    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["fecha", "hora_inicio"]
        verbose_name = "Reserva"
        verbose_name_plural = "Reservas"
        indexes = [
            models.Index(fields=["cancha", "fecha"]),
            models.Index(fields=["cliente", "fecha"]),
        ]

    def __str__(self):
        return f"{self.cliente} - {self.cancha} - {self.fecha} {self.hora_inicio}-{self.hora_fin}"

    def clean(self):
        super().clean()

        hora_apertura = time(10, 0)
        hora_cierre = time(22, 0)

        # No permitir reservas en fechas pasadas
        if self.fecha and self.fecha < timezone.localdate():
            raise ValidationError({
                "fecha": "No se pueden realizar reservas en fechas pasadas."
            })

        # Validar rango horario 10:00 a 22:00
        if self.hora_inicio and self.hora_inicio < hora_apertura:
            raise ValidationError({
                "hora_inicio": "La hora de inicio no puede ser anterior a las 10:00."
            })

        if self.hora_fin and self.hora_fin > hora_cierre:
            raise ValidationError({
                "hora_fin": "La hora de finalización no puede superar las 22:00."
            })

        # Validar que fin sea mayor que inicio
        if self.hora_inicio and self.hora_fin and self.hora_fin <= self.hora_inicio:
            raise ValidationError({
                "hora_fin": "La hora de finalización debe ser mayor que la hora de inicio."
            })

        # Validar solapamiento con otras reservas activas de la misma cancha
        if self.cancha_id and self.fecha and self.hora_inicio and self.hora_fin:
            reservas_solapadas = Reserva.objects.filter(
                cancha=self.cancha,
                fecha=self.fecha,
                estado__in=[self.Estado.PENDIENTE, self.Estado.CONFIRMADA],
                hora_inicio__lt=self.hora_fin,
                hora_fin__gt=self.hora_inicio,
            )

            if self.pk:
                reservas_solapadas = reservas_solapadas.exclude(pk=self.pk)

            if reservas_solapadas.exists():
                raise ValidationError(
                    "La cancha ya tiene una reserva en ese horario."
                )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def duracion_horas(self):
        inicio = self.hora_inicio.hour + self.hora_inicio.minute / 60
        fin = self.hora_fin.hour + self.hora_fin.minute / 60
        return fin - inicio
