from django.db import models

from .validaciones import validar_reserva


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
        validar_reserva(self)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def duracion_horas(self):
        inicio = self.hora_inicio.hour + self.hora_inicio.minute / 60
        fin = self.hora_fin.hour + self.hora_fin.minute / 60
        return fin - inicio
