from datetime import datetime, timedelta, time
from django.db import models
from canchas.models import Cancha
from clientes.models import Cliente

from django.core.exceptions import ValidationError


class Reserva(models.Model):
    ESTADO_PENDIENTE_SENA = "PENDIENTE_SENA"
    ESTADO_RESERVADO_SENA = "RESERVADO_SENA"
    ESTADO_PAGADO = "PAGADO"

    # Alias de compatibilidad con tests/referencias previas
    ESTADO_RESERVADO = ESTADO_PENDIENTE_SENA
    ESTADO_IMPAGO = ESTADO_RESERVADO_SENA

    ESTADOS_CHOICES = [
        (ESTADO_PENDIENTE_SENA, "Pendiente de seña"),
        (ESTADO_RESERVADO_SENA, "Reservado con seña"),
        (ESTADO_PAGADO, "Pago completado"),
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
        max_length=20,
        choices=ESTADOS_CHOICES,
        default=ESTADO_PENDIENTE_SENA,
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


class ConfiguracionHorario(models.Model):
    """Configuración horaria del complejo (corrido o cortado al mediodía)."""

    abre_de_corrido = models.BooleanField(
        default=True,
        help_text=(
            "Si está marcado, atiende de corrido desde apertura hasta cierre; "
            "si no, corta al mediodía."
        ),
    )
    hora_apertura = models.TimeField(default=time(8, 0))
    hora_cierre = models.TimeField(default=time(0, 0))
    cierre_mediodia = models.TimeField(
        default=time(13, 0),
        blank=True,
        null=True,
    )
    apertura_tarde = models.TimeField(
        default=time(16, 0),
        blank=True,
        null=True,
    )

    class Meta:
        verbose_name = "Configuración de horario"
        verbose_name_plural = "Configuración de horarios"

    def __str__(self):
        if self.abre_de_corrido:
            return (
                f"Corrido: {self.hora_apertura.strftime('%H:%M')} a "
                f"{self.hora_cierre.strftime('%H:%M')}"
            )
        mediodia = (
            self.cierre_mediodia.strftime("%H:%M")
            if self.cierre_mediodia
            else "--:--"
        )
        tarde = (
            self.apertura_tarde.strftime("%H:%M")
            if self.apertura_tarde
            else "--:--"
        )
        return (
            f"Cortado: {self.hora_apertura.strftime('%H:%M')}-{mediodia} y "
            f"{tarde}-{self.hora_cierre.strftime('%H:%M')}"
        )

    @classmethod
    def obtener_activa(cls):
        config, _ = cls.objects.get_or_create(pk=1)
        return config

    def save(self, *args, **kwargs):
        if not self.pk and ConfiguracionHorario.objects.exists():
            raise ValidationError(
                "Solo puede existir una configuración horaria activa."
            )
        super().save(*args, **kwargs)
