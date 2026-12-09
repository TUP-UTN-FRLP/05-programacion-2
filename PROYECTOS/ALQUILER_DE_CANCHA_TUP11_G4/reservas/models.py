from datetime import datetime, timedelta
from django.db import models
from canchas.models import Cancha
from clientes.models import Cliente


class Reserva(models.Model):
    ESTADO_RESERVADO = "RESERVADO"
    ESTADO_PAGADO = "PAGADO"
    ESTADO_IMPAGO = "IMPAGO"

    ESTADOS_CHOICES = [
        (ESTADO_RESERVADO, "Reservado"),
        (ESTADO_PAGADO, "Pago completo"),
        (ESTADO_IMPAGO, "Impago"),
    ]

    cliente = models.ForeignKey(
        Cliente,
        on_delete=models.PROTECT,
        related_name="reservas",
    )
    cancha = models.ForeignKey(
        Cancha,
        on_delete=models.PROTECT,
        related_name="reservas",
    )
    fecha = models.DateField()
    hora_inicio = models.TimeField()
    horas = models.PositiveSmallIntegerField(
        help_text="Duración de la reserva en horas (entre 1 y 3)."
    )
    estado = models.CharField(
        max_length=15,
        choices=ESTADOS_CHOICES,
        default=ESTADO_RESERVADO,
    )

    class Meta:
        verbose_name = "Reserva"
        verbose_name_plural = "Reservas"
        ordering = ["-fecha", "-hora_inicio"]

    @property
    def hora_fin(self):
        inicio_dt = datetime.combine(self.fecha, self.hora_inicio)
        return (inicio_dt + timedelta(hours=self.horas)).time()

    @property
    def monto_total(self):
        return self.cancha.precio_hora * self.horas

    def __str__(self):
        return (
            f"{self.cancha.nombre} - {self.cliente.nombre} "
            f"({self.fecha} {self.hora_inicio} - {self.get_estado_display()})"
        )
