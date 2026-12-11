from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Turno(models.Model):
    """Une un cliente con un estilista y un servicio en una fecha y hora (app 3: operaciones)."""

    class Estado(models.TextChoices):
        PENDIENTE = 'pendiente', 'Pendiente'
        CONFIRMADO = 'confirmado', 'Confirmado'
        COMPLETADO = 'completado', 'Completado'
        CANCELADO = 'cancelado', 'Cancelado'

    # Estados que ocupan la agenda del estilista.
    ESTADOS_ACTIVOS = [Estado.PENDIENTE, Estado.CONFIRMADO]

    cliente = models.ForeignKey(
        'clientes.Cliente', on_delete=models.PROTECT, related_name='turnos',
    )
    estilista = models.ForeignKey(
        'servicios.Estilista', on_delete=models.PROTECT, related_name='turnos',
    )
    servicio = models.ForeignKey(
        'servicios.Servicio', on_delete=models.PROTECT, related_name='turnos',
    )
    fecha_hora = models.DateTimeField('fecha y hora')
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PENDIENTE)
    observaciones = models.TextField(blank=True)
    creado = models.DateTimeField('creado el', auto_now_add=True)

    class Meta:
        verbose_name = 'turno'
        verbose_name_plural = 'turnos'
        ordering = ['fecha_hora']

    def clean(self):
        """Validación de datos: un turno nuevo (o reprogramado) no puede quedar en el pasado."""
        if not self.fecha_hora or not self.es_activo:
            return
        if self._fecha_cambio() and self.fecha_hora < timezone.now():
            raise ValidationError({'fecha_hora': 'No se pueden dar turnos en el pasado.'})

    def _fecha_cambio(self):
        if self._state.adding or not self.pk:
            return True
        original = Turno.objects.filter(pk=self.pk).values_list('fecha_hora', flat=True).first()
        return original != self.fecha_hora

    @property
    def fin(self):
        """Hora en que termina el turno según la duración del servicio."""
        return self.fecha_hora + timedelta(minutes=self.servicio.duracion)

    @property
    def es_activo(self):
        return self.estado in self.ESTADOS_ACTIVOS

    @property
    def color_estado(self):
        """Clase de Bootstrap para mostrar el estado como badge."""
        return {
            self.Estado.PENDIENTE: 'warning',
            self.Estado.CONFIRMADO: 'primary',
            self.Estado.COMPLETADO: 'success',
            self.Estado.CANCELADO: 'secondary',
        }[self.estado]

    def __str__(self):
        momento = timezone.localtime(self.fecha_hora).strftime('%d/%m/%Y %H:%M')
        return f'{momento} - {self.cliente.nombre_completo} con {self.estilista}'
