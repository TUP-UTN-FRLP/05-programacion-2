from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Pago(models.Model):
    """Un pago que hizo el cliente por una reserva, cargado por el personal."""

    class MedioPago(models.TextChoices):
        EFECTIVO = 'Efectivo', 'Efectivo'
        TRANSFERENCIA = 'Transferencia', 'Transferencia bancaria'
        DEBITO = 'Debito', 'Tarjeta de débito'
        CREDITO = 'Credito', 'Tarjeta de crédito'

    class Estado(models.TextChoices):
        VIGENTE = 'Vigente', 'Vigente'
        ANULADO = 'Anulado', 'Anulado'

    reserva = models.ForeignKey(
        'canchas.Reserva',
        on_delete=models.PROTECT,
        related_name='pagos',
    )
    importe = models.DecimalField(max_digits=10, decimal_places=2)
    fecha = models.DateField('fecha de pago', default=timezone.localdate)
    medio_pago = models.CharField('medio de pago', max_length=20, choices=MedioPago.choices)
    observacion = models.CharField('observación', max_length=200, blank=True)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.VIGENTE)

    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='pagos_registrados',
    )
    registrado_en = models.DateTimeField(auto_now_add=True)

    anulado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='pagos_anulados',
        null=True,
        blank=True,
    )
    anulado_en = models.DateTimeField(null=True, blank=True)
    motivo_anulacion = models.CharField('motivo de anulación', max_length=200, blank=True)

    class Meta:
        verbose_name = 'pago'
        verbose_name_plural = 'pagos'
        ordering = ['-fecha', '-registrado_en']

    def clean(self):
        super().clean()
        if self.importe is not None and self.importe <= 0:
            raise ValidationError({'importe': 'El importe debe ser mayor que 0.'})
        if self.fecha and self.fecha > timezone.localdate():
            raise ValidationError({'fecha': 'La fecha de pago no puede ser futura.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def esta_anulado(self):
        return self.estado == self.Estado.ANULADO

    def __str__(self):
        return f'Pago {self.pk} - Reserva {self.reserva_id} - ${self.importe} ({self.get_medio_pago_display()})'